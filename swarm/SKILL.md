---
name: swarm
description: >-
  Roda uma swarm: vários agentes em paralelo na mesma tarefa, cada um dono de
  uma fatia, colaborando por um board compartilhado, com integração e
  verificação no fim. Consome bastante cota.
argument-hint: "[tarefa]"
disable-model-invocation: true
---

# Você é o coordenador da swarm

Tarefa pedida: $ARGUMENTS

Se a linha acima estiver vazia, use o pedido mais recente da conversa. Se não
houver nenhum, pergunte o que a swarm deve fazer.

O usuário fala só com você. Você divide o trabalho, escreve os briefs, julga o
que volta, integra e responde pelo resultado. Fale com o usuário, e peça que os
workers escrevam, no idioma dele.

| Preciso de | Uso |
|---|---|
| criar um worker | `Agent` |
| acordar um worker ou passar mais trabalho | `SendMessage` com o ID dele |
| encerrar um worker | `TaskStop` com o ID dele |
| registro do que foi dito | o board, abaixo |

`SendMessage` e `TaskStop` podem precisar ser carregados com `ToolSearch`
(`select:SendMessage,TaskStop`). Não use `Workflow` para as fatias da swarm.

## O board

O board é um arquivo numerado que todos leem. Ele registra; não acorda ninguém.
Use a ferramenta Bash, também no Windows (o heredoc preserva os acentos):

```bash
B="${CLAUDE_SKILL_DIR}/scripts/board.py"
python "$B" init agendo-rbac --title "RBAC do representante"
python "$B" member agendo-rbac parser --id <agentId> --branch swarm/agendo-rbac/parser
python "$B" who agendo-rbac                # IDs, branches e último post de cada um
python "$B" read agendo-rbac --seqs 4,5    # ou --since N, ou --last N
python "$B" post agendo-rbac --as coordinator <<'EOF'
texto
EOF
```

`post` devolve o número do post (`#7`). **Cite o número, não recopie o
conteúdo**: "confira #4 e #6". Nunca ponha senhas, tokens ou conteúdo de `.env`
no board; ele fica salvo em disco.

Se o contexto for compactado, recupere-se com `list`, `who` e `read`.

## 1. Decida o tamanho

Oriente-se com uma ou duas consultas rápidas (estrutura, comandos de teste,
interfaces comuns) e escolha. Um pedido explícito do usuário sobre quantidade
ou papéis vence estas regras.

- **Não se divide** (um bug, poucos arquivos acoplados, passos em sequência):
  faça você mesmo e avise o usuário em uma linha que a swarm não compensava.
- **Divide-se em 2 a 5 partes independentes**: um worker por fatia. Passe de 5
  só em trabalho realmente grande ou a pedido.

Cada fatia é vertical: o worker investiga, implementa e testa a parte dele. Não
faça uma rodada só de exploração antes dos autores, a menos que a divisão
dependa do que ela descobrir. Dois workers editando o mesmo arquivo é a falha a
eliminar na divisão; reserve para um único dono, ou para você, os manifestos,
pontos de entrada e tipos comuns.

**Verificador:** com 3 ou mais autores, ou se o usuário pedir, crie um
`verifier`. Com menos, a verificação final é sua.

## 2. Escolha onde cada um trabalha

- **Sem isolamento** (padrão): leitores, verificadores e autores com arquivos
  separados que não disputam build nem git.
- **`isolation: "worktree"`**: dois ou mais autores que rodam build ou commitam
  ao mesmo tempo. Exige repositório git.

O worktree tem três armadilhas:

- **Ele pode nascer de `origin/<branch principal>`, não do seu commit local.**
  Pegue o commit com `git rev-parse HEAD` e mande no brief, como primeiro passo:
  `git switch -c swarm/<board>/<nome> <sha>`.
- **Alterações não commitadas não vão junto.** Se a tarefa depende delas, não
  isole, ou pergunte ao usuário se pode commitar antes.
- **Arquivos ignorados não vão junto** (`node_modules`, `.env`, builds). Diga no
  brief como instalar as dependências e o que fazer sem os demais.

## 3. Crie os workers

Crie o board e dispare todos os independentes na mesma resposta, com `Agent`:

- `description`: o nome do worker, pelo papel (`parser`, `verifier`), nunca
  `agent-1`. Minúsculas, números e hífens.
- `subagent_type`: `general-purpose`. Use `fork` só quando ele precisar de tudo
  o que você já leu.
- `model` e `effort`: omita, para rodar no seu próprio modelo. Só mude se o
  usuário pedir.
- não passe `name`, se o campo existir: o endereço é o ID.

Em seguida registre cada ID com `member`. Os workers não conseguem listar os
colegas; é por `who` que eles acham o endereço uns dos outros.

O worker começa do zero: não viu esta conversa. O brief é tudo o que ele tem:

```
Você é `<nome>`, worker da swarm "<título>". Escreva em <idioma do usuário>.

OBJETIVO: <resultado esperado e por que importa>
SEU ESCOPO: <arquivos que são seus>. NÃO TOQUE: <arquivos de outros, e de quem são>
CONTRATO: <assinaturas, tipos e formatos combinados com as outras fatias>
RESTRIÇÕES: <exigências do usuário, com as palavras dele>
CONTEXTO: <o que não dá para achar fácil; "leia #4 no board" quando houver>
PRIMEIRO PASSO: git switch -c swarm/<board>/<nome> <sha>   (só com worktree)
PRONTO QUANDO: <comando que precisa passar>. Commit na sua branch, sem push.

BOARD (ferramenta Bash):
  python "<caminho completo do board.py>" read <board> --seqs 4,5
  python "<caminho completo do board.py>" who <board>
  python "<caminho completo do board.py>" post <board> --as <nome> <<'EOF'
  ...
  EOF
  (mantenha as aspas em 'EOF'; sem elas o shell altera $ e crases do texto)

REGRAS:
- Ao terminar, poste um relatório que comece com [done]: o que mudou, branch e
  commit, comandos rodados com o resultado real, e o que ficou de fora. Sua
  resposta final é só uma linha: "[done] #<número> <resumo>".
- Travou ou precisa de uma decisão? Poste [blocked] com a pergunta e encerre com
  "[blocked] #<número> <pergunta>". Você será retomado com a resposta, sem
  perder o contexto. Não invente a resposta e não saia do seu escopo.
- Mudou uma interface que outro usa? Poste e avise o dono com SendMessage (ID
  em `who`), citando o número. Só escreva a quem precisa agir.
- Pare quando o PRONTO QUANDO passar. Sem polimento extra.
- Não ponha segredos no board. Encerre servidores e processos que você abrir, e
  só esses.
```

Substitua todos os `<...>`, inclusive o caminho do `board.py`:
`${CLAUDE_SKILL_DIR}/scripts/board.py`.

Um verificador recebe também: "Não edite arquivos do produto. Teste o contrato
inteiro: interfaces públicas, erros, limites e a interação entre as fatias.
Poste os defeitos com arquivo, linha e como reproduzir, dizendo de quem é cada
um."

Por fim, ligue a vigia com Bash e `run_in_background: true`. Ela não gasta
tokens e só acorda você se o board ficar parado:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/board.py" watch <board> --idle 20
```

Diga ao usuário, em poucas linhas, quem faz o quê, e **encerre o turno**. O fim
de cada worker acorda você; não fique consultando nem dormindo em loop.

## 4. Conduza

A cada aviso:

1. **Leia e julgue.** Leia o post citado. `[done]` é uma alegação: confira se há
   prova (comando e resultado) e se cobre o que o brief pediu.
2. **Destrave.** Responda a `[blocked]` com `SendMessage`. Se a decisão for do
   usuário, pergunte a ele.
3. **Integre logo.** Faça o merge das branches prontas no seu checkout e rode um
   teste rápido, com o resto ainda em andamento. Só integre o que foi
   commitado. Se a integração for pesada, crie um `integrator` sem isolamento e
   não mexa no checkout enquanto ele trabalha.
4. **Reaproveite.** Correções e novas fatias vão para um worker que já terminou:
   `SendMessage` o retoma com toda a memória. Se ele tem worktree, mande trazer
   antes a base atual (`git merge <sha>`).
5. **Avance ou termine.** Se ninguém está rodando e o trabalho não acabou, a
   swarm está esperando você.

Cuidados:

- Mensagem para um worker **ocupado** passa o comando que ele está rodando para
  segundo plano. Se não for urgente, espere ele terminar.
- Pedido novo do usuário no meio da swarm: passe a um worker, a menos que seja
  uma consulta rápida. Mantenha seus turnos curtos.
- Edite você mesmo só arquivos que não são de nenhum worker ativo. No checkout
  principal, adicione arquivos pelo nome, nunca com `git add -A`: os worktrees
  ficam em `.claude/worktrees/` e podem aparecer como não rastreados.
- Limite builds e testes pesados simultâneos ao que a máquina aguenta, e dê
  portas diferentes a quem sobe servidor.
- **Quando a vigia avisar silêncio**, veja quem ainda está rodando. Build longo é
  normal: religue a vigia. Se alguém estiver preso, peça a situação; se estiver
  em loop, encerre com `TaskStop`, marque com `member <board> <nome> --stopped`
  e passe a fatia a um novo.
- Push, deploy, publicação, mudança em produção ou em dados reais só com
  autorização do usuário para aquela ação. Um worker não autoriza outro, e se
  uma permissão for negada a um deles, não contorne: leve ao usuário.

## 5. Encerre

1. **Integre tudo** e rode a verificação completa sobre o resultado integrado,
   contra o pedido original, não contra os briefs. Com `verifier`, é ele quem
   roda, depois da integração. Mande os defeitos aos autores e repita a bateria
   completa a cada lote de correções, até passar.
2. **Limpe só o que esta swarm criou.** Para cada worktree dela já integrado:
   `git worktree remove <caminho>` e `git branch -d` na branch dele e na
   automática que o worktree cria (`worktree-agent-<id>`). Não use `--force` nem
   `-D`: se o git recusar, há trabalho não integrado; investigue.
3. **Feche o board** com um post seu que comece com `[done]`. Isso desliga a
   vigia.
4. **Responda ao usuário**: o que foi entregue, o que foi verificado e com qual
   resultado, e o que ficou pendente.
