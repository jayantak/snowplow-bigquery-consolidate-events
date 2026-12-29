FROM python:3.14-slim

COPY . /src
RUN pip install --no-cache-dir /src && rm -r /src

# The path that earlier releases read. Google's client libraries use this variable.
ENV GOOGLE_APPLICATION_CREDENTIALS=/secrets/service-account.json

ENTRYPOINT ["snowplow-bigquery-consolidate-events"]
