"""Coordena as consultas em uma thread e envia eventos para a interface."""
import queue

from .api import SAVED, Client, Aviso, load_config, save_config
from .demo import DEMO, example
from .relatorio import read, parse, process, write


def run(event, stop, path, demo, col, line, client, secret, keep):

    def report(msg):
        event.put(("status", msg))
    try:
        report("Lendo a primeira aba…")
        parsed = parse(DEMO if demo else read(path), col, line)
        header, idx, rows, names = parsed
        if demo:
            lookup = example
        else:
            if not client and not secret and SAVED.exists():
                client, secret = load_config()
            if not client or not secret:
                raise Aviso("Abra Configurar Olist e informe as duas chaves do aplicativo.")
            reply = queue.Queue()
            event.put(("confirm", (reply, f"Coluna de nomes: {header[idx]}\n{len(names)} nomes diferentes em {len(rows)} linhas.\n\nConsultar esses nomes na conta da loja que você vai autorizar?")))
            if not reply.get():
                raise Aviso("Operação cancelada.")
            api = Client(client, secret, stop, report)
            api.connect()
            lookup = api.lookup
        result = process(parsed, lookup, report, stop)
        if stop.is_set():
            raise Aviso("Operação cancelada.")
        report("Salvando a nova planilha…")
        out = write(path, header, result)
        extra = ""
        if not demo and keep:
            try:
                save_config(client, secret)
            except Exception:
                extra = "\nNão foi possível salvar as chaves para o próximo uso."
        event.put(("done", (out, len(result), sum(bool(row[-2]) for row in result), extra)))
    except Aviso as exc:
        event.put(("error", str(exc)))
    except PermissionError:
        event.put(("error", "Sem acesso ao arquivo ou à pasta. Feche o Excel e use uma pasta com permissão de gravação."))
    except Exception as exc:
        event.put(("error", "Falha ao processar o relatório ou a conexão. Confira a internet, o login e o formato do arquivo. Se necessário, salve a primeira aba como XLSX.\nDetalhe técnico: " + type(exc).__name__))
