FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY main.py creator.py grid.py player.py mock_news.py check_puzzle.py ./
RUN mkdir outputs && chown 10001:10001 outputs
COPY serve.py upload_news.py news_text.py llm_creator.py ./
COPY web ./web
COPY --chown=10001:10001 outputs ./outputs
USER 10001:10001
ENTRYPOINT ["python", "main.py"]
