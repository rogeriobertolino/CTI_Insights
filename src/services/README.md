# Serviços do front-end

`/app/upload` faz a validação local; `/app/importacao-servidor` revisa o resumo e confirma o envio. A validação local funciona sem servidor; o envio exige backend e login.

Há um único caminho até o servidor, em `uploads.js`: a store (`uploadStore.prepararPedidoEtl`) converte qualquer modelo aceito (carteira anual ou contratos) para o JSON do `ClienteDTO` e o envia a `POST /api/uploads/validadas`. O Spring revalida e repassa ao ETL em Python, que grava clientes, contratos e estatísticas do lote no PostgreSQL. `listarLotes`, `obterDashboard` e `obterRegistros` alimentam Histórico, Dashboard e Registros persistidos a partir desses mesmos lotes.

A autenticação JWT e o cadastro são consumidos por `auth.js` e `src/stores/auth.js`. A preparação para Azure está em `deploy/azure/`.
