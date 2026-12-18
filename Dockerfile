FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m solution index --tickets data/tickets/past_tickets.json
ENTRYPOINT ["python", "-m", "solution"]
CMD ["--help"]
