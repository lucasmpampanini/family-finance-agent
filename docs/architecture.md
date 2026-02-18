# Arquitetura da Base

## Camadas

- `domain`: contratos e tipos puros.
- `application`: regra de orquestracao.
- `infrastructure`: adaptadores externos.
- `shared`: configuracao e utilitarios.

## Dependencias (sentido permitido)

- `infrastructure` -> `application` -> `domain`
- `shared` pode ser usado por todas as camadas.

## Ponto de extensao principal

Para adicionar novas capacidades da API:

1. Adicione nova `ApiAction` em `domain/entities.py`.
2. Treine o prompt do interpretador em `infrastructure/agents/agno_interpreter.py`.
3. Mapeie rota e contrato de payload em `infrastructure/finance_api/action_specs.py`.
4. (Opcional) Ajuste estilo da resposta no refinador.
