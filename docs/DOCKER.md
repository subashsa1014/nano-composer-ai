# Docker development runtime

## Requirements

- Docker Engine or Docker Desktop
- Docker Compose v2

## Start

```bash
docker compose up --build
```

Open:

- Application: http://localhost:5173
- Publishing API: http://localhost:8000
- API documentation: http://localhost:8000/docs

## Stop

```bash
docker compose down
```

Preserve SQLite data:

```bash
docker compose down
```

Reset SQLite data:

```bash
docker compose down -v
```

## Individual services

```bash
docker compose up --build api
 docker compose up --build frontend
```

The API stores its SQLite database in the `nano-composer-data` Docker volume.
