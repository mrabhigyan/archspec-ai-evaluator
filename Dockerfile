FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY archspec_ai ./archspec_ai
COPY tests ./tests

RUN useradd --uid 65534 --create-home --shell /usr/sbin/nologin archspec \
    && chown -R archspec:archspec /app

USER 65534
ENTRYPOINT ["python", "-m", "archspec_ai.cli"]
CMD ["demo"]
