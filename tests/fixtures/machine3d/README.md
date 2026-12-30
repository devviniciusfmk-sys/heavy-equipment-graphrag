# Para a 5C: como testar o /machine3d/

Rodar dentro de `repo/`, com `PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1` e o python de `../../site/repo/.venv`.

- TEST DATA: `python tests/fixtures/machine3d/serve.py 8106`, URL `http://127.0.0.1:8106/machine3d/` (`?lang=pt` para português).
- API de verdade: `python -m uvicorn webdemo.server:app --port 8106`. Com série escolhida dá "No data".

## Seletores
- Peça na lista: `#parts [data-key="<chave>"]`. Marcador sobre o modelo: `#marker-<chave>`; esperar `#stage[data-ready]`. Sem WebGL2 ou sem GLB, `#stage` fica oculto. Headless: Chromium com `--use-angle=swiftshader --enable-unsafe-swiftshader`.
- Série: `[data-serial="4200"]` (4999, 5000, 5200). Motor ligado: `.engine input` (desativado).
- Resultado: `#panel`, com `data-state` = idle, loading, serial, nodata, refused, offline, closed (403) ou value.
- Valor: `#panel .value`. Marca de teste: `#panel .testdata`. Anúncio do leitor de tela: `#status`.

## Mapa (`web/machine3d/parts-map.json`)
`{model, question: "What is the {name} torque?", serials: [..], parts: [{key, name, pt, nodes: ["spec:..."]}]}`

## Troca rápida
Segurar no Playwright o `POST **/v1/ask` cujo `machine.serial` é 4200 (guardar a rota sem continuar), clicar em 5200,
esperar `data-state="value"` e só então chamar `continue_()` na rota guardada. A tela tem de seguir com o valor de 5200.
A tela também cancela o pedido anterior, então o `continue_()` pode falhar; isso é esperado.
