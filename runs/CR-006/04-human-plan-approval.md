# Human decision on the plan (Tech Lead)

Change Request: CR-006

## 1. plan: APPROVED

- **gate**: plan
- **decision**: APPROVED
- **reason**: Aprobado con condiciones: update_event recibe commit=False y la subida de capacidad con sus promociones va en una sola transacción; la promoción reutiliza la misma selección que cancel (prioritarios primero, luego orden de llegada) sin duplicar la lógica; bajar la capacidad por debajo de los registros activos lanza InvalidEventError con mensaje claro y no cambia nada; la API lee CAMPUSFLOW_ADMINS y CAMPUSFLOW_PRIORITY_USERS al iniciar (ids separados por coma, sin espacios, vacías por defecto); no tocar quién puede modificar o exportar, ni self.connection, ni código existente; tests deterministas en tests/product/test_cr006*.py, con uno que fuerce un fallo a mitad de la promoción y compruebe que la capacidad no cambia, sin debilitar aserciones existentes.
- **decided_by**: Carlos Israel Ruz Ruz
- **role**: tech_lead
- **recorded_at**: 2026-12-02T23:34:51.724384+00:00
- **scope_files**: campusflow/repository.py
