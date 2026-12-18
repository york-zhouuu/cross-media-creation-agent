FROM node:24-alpine
WORKDIR /opt/tonggan
RUN mkdir /data && chown node:node /data
COPY relay.mjs protocol.mjs ./
COPY dist/ dist/
USER node
ENV RELAY_DATA=/data PORT=17860 BIND=0.0.0.0
EXPOSE 17860
CMD ["node","relay.mjs"]
