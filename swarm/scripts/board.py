#!/usr/bin/env python3
"""Board da swarm: feed numerado, só de acréscimo, compartilhado pelos agentes.

O board guarda o que foi dito; quem acorda um agente é o SendMessage.
Os dados ficam em ~/.claude/swarms/<board>/board.jsonl (SWARM_HOME muda a raiz).

  board.py init   <board> --title "..."
  board.py post   <board> --as <nome>            (texto pela entrada padrão)
  board.py read   <board> [--since N | --seqs 4,5 | --last N]
  board.py member <board> <nome> --id <agentId> [--branch B] [--stopped]
  board.py who    <board>
  board.py watch  <board> [--idle MINUTOS]       (termina no silêncio ou no [done])
  board.py list
"""
import argparse
import contextlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("SWARM_HOME") or Path.home() / ".claude" / "swarms")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,49}")
COORDINATOR = "coordinator"


def fail(message):
    sys.exit(f"erro: {message}")


def slug(value):
    if not NAME.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"'{value}' inválido: use minúsculas, números e hífens (até 50)")
    return value


def seq_list(value):
    try:
        return {int(part.strip().lstrip("#")) for part in value.split(",")}
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' inválido: use algo como 4,5")


def feed(board):
    path = ROOT / board / "board.jsonl"
    if not path.exists():
        fail(f"o board '{board}' não existe; crie com: init {board} --title \"...\"")
    return path


@contextlib.contextmanager
def locked(folder):
    """Trava entre processos; o sistema a solta se o processo morrer."""
    with open(folder / ".lock", "a+b") as handle:
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 30
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        fail("board ocupado há 30 s; tente de novo")
                    time.sleep(0.02)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield


def load(path):
    # Uma linha sem "\n" no fim ainda está sendo escrita por outro processo.
    lines = path.read_text(encoding="utf-8").split("\n")[:-1]
    return [json.loads(line) for line in lines if line]


def append(path, event):
    with locked(path.parent):
        posts = [e for e in load(path) if e["type"] == "post"]
        if event["type"] == "post":
            event["seq"] = len(posts) + 1
        event["time"] = time.time()
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def clock(stamp):
    return datetime.fromtimestamp(stamp).strftime("%d/%m %H:%M")


def show_roster(events):
    members, last = {}, {}
    for event in events:
        if event["type"] == "member":
            members.setdefault(event["name"], {}).update(event)
        elif event["type"] == "post":
            last[event["agent"]] = event
    if not members:
        print("nenhum worker registrado")
    for name, info in members.items():
        post = last.get(name)
        said = "sem post"
        if post:
            minutes = int((time.time() - post["time"]) / 60)
            first = post["text"].splitlines()[0][:80]
            said = f"#{post['seq']} há {minutes} min: {first}"
        parts = [name, f"id={info['id']}"]
        if info.get("branch"):
            parts.append(f"branch={info['branch']}")
        if info.get("stopped"):
            parts.append("ENCERRADO")
        print("  ".join(parts + [said]))


def cmd_init(args):
    folder = ROOT / args.board
    path = folder / "board.jsonl"
    folder.mkdir(parents=True, exist_ok=True)
    with locked(folder):
        if path.exists():
            fail(f"o board '{args.board}' já existe; escolha outro nome")
        event = {"type": "title", "text": args.title, "time": time.time()}
        path.write_text(json.dumps(event, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    print(f"board criado: {path}")


def cmd_post(args):
    path = feed(args.board)
    text = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace").strip()
    if not text:
        fail("texto vazio; envie o conteúdo pela entrada padrão")
    event = append(path, {"type": "post", "agent": args.agent, "text": text})
    print(f"#{event['seq']}")


def cmd_read(args):
    events = load(feed(args.board))
    posts = [e for e in events if e["type"] == "post"]
    head = len(posts)
    if args.seqs:
        missing = sorted(args.seqs - {p["seq"] for p in posts})
        posts = [p for p in posts if p["seq"] in args.seqs]
        if missing:
            print("não existe: " + ", ".join(f"#{n}" for n in missing))
    elif args.last:
        posts = posts[-args.last:]
    else:
        posts = [p for p in posts if p["seq"] > args.since]
    print(f"[{events[0]['text']}] último post: #{head}")
    for post in posts:
        print(f"\n#{post['seq']} {post['agent']} ({clock(post['time'])})\n{post['text']}")


def cmd_member(args):
    path = feed(args.board)
    known = any(e["type"] == "member" and e["name"] == args.name for e in load(path))
    if not args.id and not known:
        fail(f"'{args.name}' ainda não foi registrado; informe --id")
    event = {"type": "member", "name": args.name, "stopped": args.stopped}
    if args.id:
        event["id"] = args.id
    if args.branch:
        event["branch"] = args.branch
    append(path, event)
    print(f"{args.name} {'encerrado' if args.stopped else 'registrado'}")


def cmd_who(args):
    show_roster(load(feed(args.board)))


def cmd_watch(args):
    path = feed(args.board)
    started = time.time()
    while True:
        events = load(path)
        posts = [e for e in events if e["type"] == "post"]
        if any(p["agent"] == COORDINATOR and p["text"].startswith("[done]")
               and p["time"] > started for p in posts):
            print("swarm encerrada")
            return
        moved = max([started] + [e["time"] for e in events])
        if time.time() - moved >= args.idle * 60:
            print(f"[silêncio] nada novo no board há {args.idle:g} min. Confira quem está preso:")
            show_roster(events)
            return
        time.sleep(min(10, max(0.2, args.idle * 6)))


def cmd_list(_args):
    paths = sorted(ROOT.glob("*/board.jsonl"), key=lambda p: -p.stat().st_mtime)
    if not paths:
        print("nenhum board")
    for path in paths:
        events = load(path)
        posts = sum(e["type"] == "post" for e in events)
        print(f"{path.parent.name}  {posts} posts  {clock(events[-1]['time'])}  {events[0]['text']}")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, board=True):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        if board:
            sub.add_argument("board", type=slug)
        return sub

    command("init", cmd_init).add_argument("--title", required=True)
    command("post", cmd_post).add_argument("--as", dest="agent", type=slug, required=True)
    read = command("read", cmd_read).add_mutually_exclusive_group()
    read.add_argument("--since", type=int, default=0)
    read.add_argument("--seqs", type=seq_list)
    read.add_argument("--last", type=int)
    member = command("member", cmd_member)
    member.add_argument("name", type=slug)
    member.add_argument("--id")
    member.add_argument("--branch")
    member.add_argument("--stopped", action="store_true")
    command("who", cmd_who)
    command("watch", cmd_watch).add_argument("--idle", type=float, default=20)
    command("list", cmd_list, board=False)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
