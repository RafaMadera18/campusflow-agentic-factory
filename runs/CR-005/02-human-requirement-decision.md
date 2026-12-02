# Human decision on the requirements (Product Owner)

Change Request: CR-005

## 1. requirements: APPROVED

- **gate**: requirements
- **decision**: APPROVED
- **reason**: Política de prioridad: los usuarios prioritarios son un conjunto configurable de ids inyectado en el Service, vacío por defecto. Un evento popular es el que está lleno y tiene lista de espera. La prioridad nunca salta la capacidad: solo ordena la lista de espera, con los prioritarios delante de los no prioritarios. Entre prioritarios, y entre no prioritarios, el orden es FIFO por orden de llegada. Al cancelar un registro activo se promueve al primero de esa lista. Por debajo de la capacidad el registro no cambia.
- **decided_by**: Rafael Leonardo Madera López
- **role**: product_owner
- **recorded_at**: 2026-12-02T04:55:04.095037+00:00
