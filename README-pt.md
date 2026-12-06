# Quati Core 🦡

> **Núcleo local de agente autônomo — memória, planejamento, autorização humana, auditoria HMAC e execução fail-closed.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen)]()

**Criado por Marcelo Sampaio ([@Sampaio12](https://github.com/Sampaio12))**

O Quati Core é o coração de um agente autônomo que roda **inteiro na sua máquina**: ele lembra fatos, transforma objetivos em planos inspecionáveis e os executa — mas só com aprovação humana, só dentro de um sandbox, e com cada passo registrado numa cadeia de auditoria criptográfica.

A ideia central, em uma frase: **a IA propõe, o humano aprova, tudo é auditado.**

## Por que o Quati Core é diferente

- **Local e offline por padrão** — só biblioteca padrão do Python. Sem nuvem, sem API key, nada sai da sua máquina.
- **Fail-closed** — se a autorização, a política ou a auditoria falhar, nada executa.
- **Sem autoaprovação** — o agente nunca aprova a própria operação nem concede permissão a si mesmo.
- **Auditável** — cada evento é encadeado com HMAC-SHA256. Qualquer adulteração quebra a cadeia e bloqueia a execução.
- **Memória que respeita segredos** — fatos e episódios vivem em SQLite; qualquer coisa parecida com credencial é recusada na gravação.

## Início rápido

```bash
git clone https://github.com/Sampaio12/quati-core.git
cd quati-core
python -m unittest discover -s tests -v

# Demonstração guiada (segura, local, usa diretório temporário)
python -m quati demo

# Planejar um objetivo
python -m quati plan "check workspace"

# Lembrar um fato (nunca um segredo)
python -m quati remember owner "Marcelo Sampaio"
python -m quati recall owner
```

## Como funciona

```
objetivo → Planner (plano + níveis de risco)
         → Policy (autorização humana de uso único, com expiração)
         → Executor (ações permitidas, sandbox, fail-closed)
         → Audit (cadeia HMAC-SHA256)
```

| Módulo | Responsabilidade |
| --- | --- |
| `quati/agent.py` | O loop do agente: propor → aprovar → executar → auditar |
| `quati/planner.py` | Objetivo → plano inspecionável de passos com níveis de risco |
| `quati/policy.py` | Autorizações humanas de uso único, com expiração |
| `quati/executor.py` | Ações permitidas dentro de um sandbox, fail-closed |
| `quati/audit.py` | Log de auditoria encadeado com HMAC-SHA256 |
| `quati/memory.py` | Fatos + episódios em SQLite; recusa guardar segredos |
| `quati/cli.py` | `python -m quati demo / plan / status / audit` |

## Regras de segurança

1. Passos de baixo risco rodam livremente; passos de risco médio precisam de autorização humana.
2. Passos de alto risco precisam de autorização **e** de confirmação humana explícita.
3. Autorizações são de uso único e expiram em 15 minutos.
4. Só ações permitidas rodam, só dentro do sandbox.
5. Uma cadeia de auditoria quebrada bloqueia toda a execução.
6. A chave HMAC vem só da variável de ambiente `QUATI_HMAC_KEY` (64 hex, 32 bytes) — nunca do repositório.

## Exemplos

- `examples/demo.py` — execução completa em diretório temporário.
- `docs/ARCHITECTURE.md` — diagramas, componentes e como estender.

## Testes

```bash
python -m unittest discover -s tests -v
```

## Projetos relacionados

- [ARES](https://github.com/Sampaio12/ares) — Autonomous Risk & Enterprise Security, construído com os mesmos princípios.
- [nox-shield](https://github.com/Sampaio12/nox-shield) — auditor defensivo de código Python.
- [jailbreak-guard](https://github.com/Sampaio12/jailbreak-guard) — detector de jailbreak / prompt injection.

## Licença

MIT — veja [LICENSE](LICENSE).
