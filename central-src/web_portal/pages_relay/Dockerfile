FROM python:3.12-slim
RUN useradd -r -u 10001 pages && mkdir /app /data && chown pages /data
COPY relay.py lp_render.py /app/
USER pages
WORKDIR /app
EXPOSE 3100
CMD ["python", "-u", "relay.py"]
