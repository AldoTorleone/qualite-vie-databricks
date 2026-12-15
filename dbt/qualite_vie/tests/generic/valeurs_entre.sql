{#
  Test générique : la colonne reste entre min_value et max_value (bornes comprises).
  Les valeurs vides ne sont pas testées (un test not_null s'en charge).
  Comme tout test dbt, il échoue s'il renvoie au moins une ligne.
#}
{% test valeurs_entre(model, column_name, min_value, max_value) %}

select {{ column_name }}
from {{ model }}
where {{ column_name }} < {{ min_value }}
   or {{ column_name }} > {{ max_value }}

{% endtest %}
