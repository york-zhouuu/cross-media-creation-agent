"""Persistent SQLite queue. Analysis runs outside the short claim and publish transactions."""

import argparse
import secrets
import sqlite3
import threading
import time
from collections import Counter

from ..records import Conflict, Library, encode, ref
from .index import PIPELINE, TraitIndex, inputs


class Jobs(TraitIndex):
    def status(self, target):
        self.lib._resolve(target)
        if not self.lib.traits_enabled:
            return {"state": "disabled"}
        job = self._one(
            "SELECT state,detail FROM trait_jobs WHERE owner=? AND target=? AND version=?",
            target["id"],
            target["version"],
        )
        return dict(state=job["state"], detail=job["detail"]) if job else {"state": "not_indexed"}

    def enqueue(self, target=None, *, force=False):
        if not self.lib.traits_enabled:
            raise ValueError("特质索引未启用")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = (
                [self.lib._resolve(target, editing=True)]
                if target
                else (r for k in ("asset", "span", "expression") for r in self.lib._current(k))
            )
            count = 0
            for r in rows:
                if r.get("withdrawn") or r["kind"] not in ("asset", "span", "expression"):
                    continue
                count += self.db.execute(
                    "INSERT INTO trait_jobs VALUES(?,?,?,?,'pending',NULL,NULL,NULL) "
                    "ON CONFLICT(owner,target,version) DO UPDATE SET pipeline=excluded.pipeline,"
                    "state='pending',token=NULL,lease=NULL,detail=NULL "
                    "WHERE ? OR pipeline!=excluded.pipeline OR state IN ('failed','unavailable')",
                    (self.owner, r["id"], r["version"], PIPELINE, force),
                ).rowcount
        return count

    def claim(self, target=None):
        if not self.lib.traits_enabled:
            return None
        sql = (
            "SELECT target AS id,version FROM trait_jobs WHERE owner=? AND "
            "(state='pending' OR (state='running' AND lease<?))"
        )
        args = [self.owner, time.time()]
        if target:
            sql += " AND target=? AND version=?"
            args.extend((target["id"], target["version"]))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(sql + " ORDER BY rowid LIMIT 1", args).fetchone()
            if row is None:
                return None
            token = secrets.token_hex(16)
            self.db.execute(
                "UPDATE trait_jobs SET token=?,lease=?,state='running' "
                "WHERE owner=? AND target=? AND version=?",
                (token, time.time() + 120, self.owner, row["id"], row["version"]),
            )
            return ref(row), token

    def finish(self, job, observations, state="ready", detail=None, stage="collection", transcript=None):
        from .providers import publish_transcript

        target, token = job
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if not self._one(
                "SELECT 1 FROM trait_jobs WHERE owner=? AND token=? AND target=? AND version=?",
                token,
                target["id"],
                target["version"],
            ):
                return "stale"
            if state in ("ready", "no_evidence"):
                try:
                    inputs(self.lib, target)
                except Conflict:
                    state = "stale"
                except LookupError:
                    state = "unavailable"
                else:
                    if transcript:
                        current = self.transcript(target)
                        if not current or (current["producer"] == "model" and current["state"] == "current"):
                            publish_transcript(self, target, **transcript, stage=stage)
                    else:
                        self.publish(target, observations, stage=stage, replace=True)
            self.db.execute(
                "UPDATE trait_jobs SET state=?,detail=?,token=NULL,lease=NULL WHERE owner=? AND token=?",
                (state, detail, self.owner, token),
            )
        return state

    def process(self, job, stage="collection"):
        from .extract import extract

        try:
            report = extract(self.lib, job[0])
            return self.finish(job, **report, stage=stage)
        except Conflict:
            return self.finish(job, [], "stale", "来源已更新")
        except LookupError:
            return self.finish(job, [], "unavailable", "原件或授权不可用")
        except Exception as exc:  # One bad decoder must not stop subsequent items.
            # Record a redacted error class, never persist raw personal input in logs.
            return self.finish(job, [], "failed", "提取失败，可重试 " + type(exc).__name__)

    def drain(self, limit=None):
        counts = Counter()
        while limit is None or sum(counts.values()) < limit:
            job = self.claim()
            if not job:
                break
            counts[self.process(job)] += 1
        return dict(counts)

    def ensure(self, target, stage="use", force=False):
        inputs(self.lib, target)
        state = self.status(target)["state"]
        if force or state in ("failed", "not_indexed", "unavailable"):
            self.enqueue(target, force=force)
        job = self.claim(target)
        if job:
            self.process(job, stage)
        return self.status(target)


def background(lib):
    """MCP workers use their own connections. Interrupted leases can be reclaimed."""
    stop = threading.Event()
    if not lib.traits_enabled:
        return stop

    def loop():
        with Library(lib.root, owner=lib.owner, blocked=lib.blocked) as worker:
            jobs = Jobs(worker)
            while not stop.is_set():
                try:
                    if jobs.drain(limit=1):
                        continue
                except sqlite3.Error:
                    pass
                stop.wait(0.4)

    threading.Thread(target=loop, daemon=True, name="tonggan-traits").start()
    return stop


def main():
    parser = argparse.ArgumentParser(description="处理通感本地特质队列")
    parser.add_argument("library")
    parser.add_argument("--backfill", action="store_true", help="补算旧库与重试暂不可用的输入")
    parser.add_argument("--watch", action="store_true", help="在电脑后台持续接收任务")
    args = parser.parse_args()
    with Library(args.library) as lib:
        jobs = Jobs(lib)
        if args.backfill:
            jobs.enqueue()
        while True:
            results = jobs.drain()
            if results or not args.watch:
                print(encode(results), flush=True)
            if not args.watch:
                return
            time.sleep(1)
