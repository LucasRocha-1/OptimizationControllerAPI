# OptimizationControllerAPI

Biblioteca genérica de **otimização cooperativa por tiers**, extraída do OptimizationDirector do mod XenoDirector.

Controla *quando* subsistemas pesados devem rodar, empurra sistemas “frios” para Background/Hibernating, mantém filas de trabalho sob orçamento e oferece um gate `allow_heavy(subsystem)` — sem exigir multi-threading do loop principal do host.

## Ideia central

Em engines e apps long-running o ganho maior costuma ser **não fazer trabalho inútil**, não criar threads mágicas.

| Tier | Significado | Intervalo típico |
|------|-------------|------------------|
| `FOREGROUND` | Crítico (input, combate, UI) | quase todo tick |
| `SECONDARY` | Importante, não urgente | curto |
| `BACKGROUND` | Análises, limpeza, sistemas frios | longo |
| `HIBERNATING` | Quase parado; só wake-up periódico | muito longo |

Cada subsistema tem **Heat** (0..1). Atividade sobe o heat e o tier; ociosidade baixa até hibernar.

## Instalação

```bash
cd OptimizationControllerAPI
pip install -e .
```

## Uso mínimo

```python
from opt_controller import (
    OptimizationController, WorkTier, SubsystemId,
)

opt = OptimizationController()
opt.register_subsystem("pathfinding", WorkTier.FOREGROUND, check_interval=1)
opt.register_subsystem("wildlife", WorkTier.BACKGROUND, check_interval=30)
opt.register_subsystem("analytics", WorkTier.HIBERNATING, check_interval=300)

# No loop principal do host:
for tick in range(1000):
    opt.tick(tick)

    if opt.allow_heavy("wildlife"):
        # roda lógica cara de wildlife
        opt.report_activity("wildlife")

    # trabalho deferred sob orçamento de ms
    opt.enqueue("analytics", lambda: print("rebuild stats"), label="stats")
    opt.drain_queue(budget_ms=2.0)
```

## API principal

- `register_subsystem(id, tier, check_interval)`
- `allow_heavy(id)` / `should_run(id)` — gate antes de lógica pesada
- `report_activity(id)` — marca o sistema como quente
- `enqueue(id, fn, label=...)` + `drain_queue(budget_ms=...)`
- `SafeBackgroundQueue` — fila opcional em thread para compute puro (sem tocar estado do host)
- `IOptimizationBrain` — observers que aconselham o scheduler

## Integração

Use em:
- loops de jogo (Unity/Godot/custom)
- serviços com muitos módulos periódicos
- tools desktop com painéis/análises caras

Combine com **GenericStorytellerAPI** registrando `"storyteller"` / `"incidents"` como subsistemas e consultando `allow_heavy` antes de `orchestrator.propose`.

## Estrutura

```
src/opt_controller/
  __init__.py
  tiers.py
  scheduler.py
  queue.py
  controller.py
  brains.py
examples/
  basic_demo.py
tests/
  test_scheduler.py
```
