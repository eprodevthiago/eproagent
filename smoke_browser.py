"""Test deterministic browser operations before adding the agent."""
import asyncio
from operations import Browser, analyze_pdf, prepare_message, audit
async def main():
    browser=Browser()
    try:
        print(await browser.open()); print(await browser.login()); print(await browser.inspect())
        result=await browser.download('entregas'); audit('download',result)
        analysis=analyze_pdf(result['arquivo']); audit('analysis',analysis)
        audit('prepare',prepare_message(result['arquivo'],f"Pedidos: {analysis['total']}; atrasados: {analysis['atrasados']}"))
    finally: await browser.close()
if __name__=='__main__': asyncio.run(main())
