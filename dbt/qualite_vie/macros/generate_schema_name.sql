{#
  Par défaut, dbt préfixe les schémas personnalisés par le schéma du profil :
  un modèle avec +schema: gold irait dans « silver_gold ». On veut exactement
  les schémas silver et gold créés par notebooks/00_setup.py, donc on renvoie
  le schéma demandé tel quel.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
