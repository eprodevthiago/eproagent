"""Probe Telegram without Claude; optional one authorized fresh-PDF transmission."""
import argparse
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')
from telegram import check_connection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--enviar', metavar='PDF', help='Use a NEW demonstration PDF, never the uncertain document.')
    args = parser.parse_args()
    if not args.enviar:
        result = check_connection()
    else:
        from operations import send_telegram, audit, checked_pdf
        path = checked_pdf(args.enviar)
        print('PDF autorizado:', path.name)
        if input('Confirmo um envio real de um NOVO PDF ao chat de teste? [s/N]: ').strip().lower() != 's':
            result = {'status': 'NAO_AUTORIZADO'}
        else:
            result = send_telegram(path.name, 'EproAgent | Diagnostico controlado da ferramenta MCP (sem IA).')
            audit('diagnostico_telegram', result)
    print('EPRO_DIAG ' + json.dumps(result, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('EPRO_DIAG ' + json.dumps({'ok':False,'diagnostico':'FALHA_LOCAL','tipo':type(exc).__name__}))
        sys.exit(1)
