"""本地只读入口。库路径来自启动参数，标准输入只接收结构化查询。"""
import argparse
import json
import sqlite3
import sys

from .records import Library, encode


def main():
    parser = argparse.ArgumentParser(description="读取已授权的通感记录")
    parser.add_argument("library")
    args = parser.parse_args()
    try:
        query = json.load(sys.stdin)
        with Library(args.library, readonly=True) as lib:
            print(encode({"records": lib.read(**query)}))
    except (LookupError, ValueError, TypeError, sqlite3.Error) as error:
        message = str(error) if isinstance(error, (LookupError, ValueError)) else "无法读取，请核对参数与库权限"
        print(encode({"error": message}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
