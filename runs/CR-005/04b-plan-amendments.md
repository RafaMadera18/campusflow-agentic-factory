# Amendments of the Tech Lead to the approved plan

Change Request: CR-005

## 1. plan: amendment

- **gate**: plan
- **kind**: amendment
- **instruction**: Corrige tres incumplimientos de las condiciones. 1) register NO cambia: borra de register todo el bloque que reordena la lista de espera (borrar y reinsertar registros) y deja register terminando con el add_registration original sin parametro commit; quita ese parametro de add_registration. 2) Restaura find_first_waitlisted en campusflow/repository.py tal como estaba y deja list_waitlisted como metodo adicional; no borres codigo existente. 3) La prioridad solo se aplica en cancel al elegir a quien promover: el primer usuario de priority_users en la lista (orden por id), si no hay ninguno el primero de la lista; sigue en una transaccion con commit=False. Corrige tambien ruff: lineas de 100 caracteres como maximo, imports ordenados y sin import pytest sin usar en tests/product/test_cr005.py. No debilites ninguna asercion.
- **decided_by**: Rafael Leonardo Madera López
- **role**: tech_lead
- **recorded_at**: 2026-12-02T05:05:23.410391+00:00

## 2. plan: amendment

- **gate**: plan
- **kind**: amendment
- **instruction**: Los tres tests rojos tienen expectativas equivocadas; el codigo de campusflow/ es correcto y NO debe cambiarse. 1) test_ac_cr005_2_waitlist_priority_ordering: con capacidad 1 el primer usuario registrado queda ACTIVE, no en lista de espera; la lista de espera esperada empieza en el segundo registrado. 2) test_ac_cr005_4_promotion_via_cancellation y test_ac_cr005_4_promotion_fifo_priority_only: entre usuarios prioritarios rige el orden de llegada (FIFO), asi que se promueve primero al prioritario que se registro antes (si vip-2 se registro antes que vip-1, se promueve vip-2). Corrige solo esas expectativas en tests/product/test_cr005.py y tests/product/test_cr005_strengthened.py, y los comentarios que digan lo contrario. No cambies aserciones sobre la prioridad frente a no prioritarios y no toques campusflow/.
- **decided_by**: Rafael Leonardo Madera López
- **role**: tech_lead
- **recorded_at**: 2026-12-02T21:47:06.483610+00:00
