# Skill Swarm

Skill `/swarm` para o Claude Code: vários agentes em paralelo na mesma tarefa,
cada um dono de uma fatia, com board compartilhado, integração e verificação.
Adaptada das skills nativas `native_swarm*` do Antigravity.

## Requisitos

- Claude Code
- Python 3.10 ou mais novo, disponível como `python`
- Git, para isolar os autores em worktrees
- No Windows, Git Bash

## Instalação

Clone o repositório e crie um atalho para a pasta `swarm`.

Windows (PowerShell), dentro do clone:

```powershell
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\swarm" -Target "$PWD\swarm"
```

Linux e macOS, dentro do clone:

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/swarm" ~/.claude/skills/swarm
```

Mover ou apagar o clone quebra o atalho.

## Uso

```
/swarm <o que você quer fazer>
```

A skill só roda quando você digita o comando, porque consome bastante cota.

Os boards ficam em `~/.claude/swarms/`. Para consultar, dentro do clone:

```bash
python swarm/scripts/board.py list
python swarm/scripts/board.py read <board>
```

## Arquivos

- `swarm/SKILL.md`: as instruções do coordenador
- `swarm/scripts/board.py`: o board (só biblioteca padrão)

## Teste automatizado pelo Git Bash

Defina `MSYS_NO_PATHCONV=1` antes de `claude -p "/swarm ..."`. Sem isso, o Git
Bash troca `/swarm` por um caminho de arquivo e a skill não carrega.
