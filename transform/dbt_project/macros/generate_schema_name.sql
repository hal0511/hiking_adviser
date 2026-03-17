-- =============================================================================
-- transform/dbt_project/macros/generate_schema_name.sql
--
-- dbtのスキーマ命名をカスタマイズするマクロ。
--
-- なぜ必要か:
--   dbtはデフォルトで「プロファイルのschema」+「モデルのschema」を
--   アンダースコアで結合する。
--   profiles.ymlのschema=stg、モデルのschema=outの場合:
--   デフォルト → "stg_out" （意図しない名前になる）
--   このマクロ → "out"     （指定した通りの名前になる）
--
-- このマクロはdbtの公式ドキュメントで推奨されているカスタマイズ。
-- =============================================================================

{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ default_schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}