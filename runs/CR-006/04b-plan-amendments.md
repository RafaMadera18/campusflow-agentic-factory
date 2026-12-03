# Amendments of the Tech Lead to the approved plan

Change Request: CR-006

## 1. plan: amendment

- **gate**: plan
- **kind**: amendment
- **instruction**: Lo único que falla es ruff, todos los tests pasan: ordena los imports de campusflow/api.py (import os en su propio bloque, separado de los imports de fastapi y pydantic, y esos en orden alfabético) y de tests/product/test_cr006.py (terceros y propios en bloques separados), y parte en dos la línea de tests/product/test_cr006.py que pasa de 100 caracteres. No cambies nada más: el código de campusflow/ ya cumple las condiciones, no toques la lógica ni debilites ninguna aserción.
- **decided_by**: Carlos Israel Ruz Ruz
- **role**: tech_lead
- **recorded_at**: 2026-12-02T23:42:25.147145+00:00
