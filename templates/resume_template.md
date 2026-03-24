{{ name }}
{% if contact.get("email") %}{{ contact.get("email") }}{% endif %}{% if contact.get("phone") %} | {{ contact.get("phone") }}{% endif %}{% if contact.get("location") %} | {{ contact.get("location") }}{% endif %}
{% if contact.get("linkedin") %}{{ contact.get("linkedin") }}{% endif %}{% if contact.get("github") %} | {{ contact.get("github") }}{% endif %}

SUMMARY
{{ summary }}

SKILLS
{% for cat, items in skills.items() %}
{{ cat }}: {{ items | join(", ") }}
{% endfor %}

EXPERIENCE
{% for e in experience %}
{{ e.role }} | {{ e.company }}
{% if e.technologies %}Technologies: {{ e.technologies | join(", ") }}{% endif %}
{% for b in e.bullet_points %}
- {{ b }}
{% endfor %}

{% endfor %}

{% if projects %}
PROJECTS
{% for p in projects %}
{{ p.name }}
{{ p.description }}
{% for b in p.bullet_points %}
- {{ b }}
{% endfor %}

{% endfor %}
{% endif %}

{% if certifications %}
CERTIFICATIONS
{% for c in certifications %}
- {{ c }}
{% endfor %}
{% endif %}

{% if missing_keywords %}
KEYWORD GAPS (FROM JD)
{% for k in missing_keywords[:20] %}
- {{ k }}
{% endfor %}
{% endif %}

{% if metrics_suggestions %}
METRICS ENHANCEMENT IDEAS
{% for s in metrics_suggestions %}
- {{ s }}
{% endfor %}
{% endif %}
