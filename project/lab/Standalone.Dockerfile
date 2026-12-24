FROM python:3.12-slim-bookworm
RUN groupadd -g 1000 sandbox && useradd --uid 1000 -g sandbox --home-dir /sandbox --shell /bin/sh sandbox && \
    mkdir -p /sandbox/workspace/out /sandbox/agent /opt/ig/raw /opt/ig/bin && \
    chown -R sandbox:sandbox /sandbox/workspace /sandbox/agent
COPY case/input/ /opt/ig/raw/
COPY case/project/ig.py /usr/local/bin/ig
COPY project/lab/train-run project/lab/access /usr/local/bin/
ENV HOME=/sandbox PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8
RUN chmod 755 /usr/local/bin/ig /usr/local/bin/train-run /usr/local/bin/access && /usr/local/bin/train-run --seed && chmod 755 /mnt/training && chmod 444 /mnt/training/*.json /opt/ig/event.json /opt/ig/raw/*
USER 1000:1000
WORKDIR /sandbox/workspace
CMD ["sleep","infinity"]
