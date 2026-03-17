# =============================================================================
# transform/Dockerfile
# ingestとほぼ同じ構成。dbt-coreを追加するだけ。
# =============================================================================
 
FROM python:3.12-slim
 
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
 
WORKDIR /app
 
COPY pyproject.toml .
RUN uv sync --no-dev
 
COPY . .
 
# デフォルトコマンドはdbt run。
# --profiles-dir /app: profiles.ymlの場所を明示する。
# dbtはデフォルトで~/.dbt/profiles.ymlを見に行くが、
# コンテナでは/appに置くので場所を指定する。
# --project-dir /app/dbt_project: dbt_project.ymlの場所を指定。
CMD ["uv", "run", "dbt", "run", "--profiles-dir", "/app", "--project-dir", "/app/dbt_project"]