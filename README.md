# B737 Estudos — app de quiz para o Pedro

Site estático (PWA) que funciona offline no iPhone. Tudo o que vai para o ar está na pasta `app/`.

## Publicar (grátis, sem programar)

**Netlify Drop (mais simples):**
1. Crie uma conta grátis em https://app.netlify.com
2. Abra https://app.netlify.com/drop e arraste a pasta `app` inteira para a página.
3. O Netlify gera um link (`https://algum-nome.netlify.app`). Em *Site configuration → Change site name* dá para trocar o nome.
4. Para atualizar depois: no site, aba *Deploys*, arraste a pasta `app` de novo.

Dica: o material é de terceiros (FlightSafety etc.), então não divulgue o link publicamente.

## No iPhone do Pedro
1. Abrir o link no **Safari** (não funciona instalar pelo Chrome no iPhone).
2. Botão Compartilhar → **Adicionar à Tela de Início**.
3. Abrir uma vez com internet. Depois funciona sem internet.

O progresso fica salvo só no Safari do iPhone. Se ele apagar os dados do Safari, perde o histórico.

## Testar no computador
```powershell
python -m http.server 8737 --directory app
```
e abra http://localhost:8737

## Regenerar as perguntas
Os scripts em `tools/` geram `app/questions.js`. Os dados já extraídos/transcritos dos PDFs e as pesquisas de gabarito ficam em `tools/data/`:
- `parse_ng.py`, `parse_oral2.py`: extraem do 737 NG Questionnaire e do Questionário Oral 2.
- `parse_banco_manual.py`: junta a transcrição do PDF escaneado da FlightSafety com o gabarito.
- `python tools/build_data.py tools/data app`: unifica temas, junta perguntas repetidas e gera `questions.js` + `sw.js`.
- `make_icons.py app/icons`: ícones.

Depois de mudar qualquer arquivo do app, rode `build_data.py` de novo (ele atualiza a versão do cache offline, senão o iPhone continua com a versão antiga).
