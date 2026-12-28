{% macro safe_cast(expr, target_type) -%}
  {%- if target.type == 'bigquery' -%}
    SAFE_CAST({{ expr }} AS {{ target_type }})
  {%- else -%}
    TRY_CAST({{ expr }} AS {{ target_type }})
  {%- endif -%}
{%- endmacro %}
