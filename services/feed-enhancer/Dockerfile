FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY prompts ./prompts
COPY profiles.yaml config.example.yaml ./
COPY tests ./tests
# A failing test fails the build, so a broken image never gets deployed.
RUN python -m unittest discover -s tests -t . -v
USER 1000:1000
EXPOSE 8020
CMD ["python", "-m", "app.main"]
