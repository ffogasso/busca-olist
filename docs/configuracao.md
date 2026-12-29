# Configuração do Olist ERP

O [guia de aplicativos da Olist](https://ajuda.olist.com/hubs-e-plataformas-via-api/aplicativos-api-v3-configuracoes-e-utilizacao) descreve os planos compatíveis, as permissões e a extensão Gestão de Aplicativos. Confirme esses requisitos na conta da loja antes de configurar o programa.

## Primeira conexão

1. Com autorização da loja, acesse **Configurações → Geral → Aplicativos → Novo aplicativo**.
2. Escolha um nome, como **Busca Olist**. No campo de redirecionamento, cadastre exatamente `http://127.0.0.1:45719/retorno`.
3. Conceda somente leitura de Contatos e salve. Confira também se o usuário que fará login pode ler esses cadastros.
4. Abra os detalhes do aplicativo. No computador da loja, clique em **Configurar Olist** e preencha **Client ID** e **Client Secret**. Não compartilhe essas chaves em mensagens, commits ou capturas de tela.
5. Escolha o relatório e inicie a busca. Confira a conta no navegador e conclua a autorização. Volte ao programa quando receber a confirmação.

A porta local recebe o retorno do navegador durante a autorização. Se a conta rejeitar o endereço local, confirme com a TI quais tipos de redirecionamento ela aceita. O aplicativo deve ser adaptado antes de usar um endereço diferente.

## Armazenamento das chaves no Windows

A opção **Lembrar** usa a proteção de dados do perfil do Windows. Após uma consulta bem-sucedida, o programa grava as chaves do aplicativo em `%LOCALAPPDATA%\BuscaOlist\aplicativo.bin`. Os tokens da sessão ficam em memória. Em um perfil compartilhado, deixe **Lembrar** desmarcado.

**Esquecer chaves** remove a cópia local. Para revogar o acesso ou substituir uma chave exposta, use a administração do ERP.

## Validação na loja

- Faça um primeiro teste com uma pequena exportação autorizada. Confira os nomes e os números diretamente no ERP, incluindo um caso com compras repetidas.
- Compare a quantidade e a ordem dos pedidos e os totais antes de usar o novo arquivo. Confira os valores ausentes e os registros marcados como pendência.
- O telefone pertence ao cadastro atual. Ele pode ter mudado desde a compra. Prefira um identificador estável do cliente se uma exportação futura permitir.

## Diagnóstico

| Sintoma | O que conferir |
| --- | --- |
| A coluna de nomes não aparece | Em **Ajustes do relatório**, indique a letra da coluna e a linha dos títulos. Para nomes na coluna B e títulos na terceira linha, use B e 3. |
| A autorização expira | Confira a URL cadastrada, feche outras instâncias do aplicativo e reinicie a busca. |
| A Olist recusa a leitura | Verifique o acesso do usuário e a permissão do aplicativo para consultar contatos. |
| A busca pausa | O limite de requisições é compartilhado pela conta. A aplicação aguarda antes de tentar de novo. |
| Existem mais de mil resultados para um nome | A consulta fica pendente quando a busca ainda tem páginas depois de mil registros avaliados. Confira o pedido no ERP. |

Consulte a [referência de listagem de contatos da API v3](https://api-docs.erp.olist.com/api-reference/contatos/listar-contatos) para os parâmetros e campos retornados.
