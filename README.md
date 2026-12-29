# Busca Olist

Aplicativo em Python que lê um relatório mensal de vendas, consulta o cadastro de contatos do Olist ERP e gera um novo Excel com sugestões de telefone para conferência.

O projeto nasceu de uma tarefa manual em uma loja. O relatório trazia o nome do cliente, o valor do pedido, o frete e o total da compra. Para preencher a quinta coluna, era preciso abrir cada cadastro. O Busca Olist pesquisa cada nome distinto uma vez por execução e mantém todas as compras na ordem original.

**Estado do projeto** — Protótipo com demonstração offline. Os testes usam dados fictícios e simulam as respostas da API. A integração com uma conta real da loja ainda precisa de validação.

## Veja o resultado

Na demonstração, cinco pedidos geram quatro buscas simuladas. Joana fez duas compras e aparece duas vezes. Há dois cadastros de Ana, então a aplicação deixa o telefone em branco.

| Cliente | Pedido | Frete | Total | Telefone sugerido | Conferência |
| --- | ---: | ---: | ---: | --- | --- |
| Joana Exemplo | R$ 80 | R$ 15 | R$ 95 | (00) 90000-0001 | Sugestão por nome |
| ANA TESTE | R$ 120 | R$ 10 | R$ 130 | | Nome repetido |
| Beto Modelo | R$ 50 | R$ 0 | R$ 50 | | Nome não encontrado |
| Joana Exemplo | R$ 10 | R$ 2 | R$ 12 | (00) 90000-0001 | Sugestão por nome |
| Lua Modelo | R$ 90 | R$ 0 | R$ 90 | | Sem número válido |

O nome é o único identificador disponível no relatório. Mesmo uma correspondência única pode pertencer a outra pessoa. Confira a identidade antes de usar qualquer número. Os valores da compra não identificam o cliente.

## Teste sem conta da Olist

Use Python 3.10 ou superior. No Windows, abra `Iniciar.bat` e clique em **Testar sem login**. Na primeira execução, o script cria um ambiente virtual e instala as dependências. A interface gráfica requer Tcl/Tk.

Para rodar pelo terminal do VS Code, abra a pasta do projeto e execute no PowerShell.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m busca_olist --demo
```

No Linux, a demonstração funciona sem interface gráfica.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m busca_olist --demo
```

O resultado é um arquivo XLSX na pasta `saida/`. Use `--demo --saida outra_pasta` para mudar o destino. Após a instalação, a demonstração funciona sem internet.

## Consultar o ERP

1. Siga o [guia de configuração da Olist](docs/configuracao.md) com a pessoa responsável pela conta da loja.
2. Abra `Iniciar.bat` ou execute `python -m busca_olist` no ambiente virtual.
3. Selecione o relatório em XLSX, XLS ou CSV. Confira a coluna de nomes e a quantidade de nomes distintos.
4. Clique em **Buscar telefones e salvar** e autorize a conta correta no navegador.
5. Abra a nova planilha na pasta do relatório e filtre a coluna **Conferência** para revisar as pendências.

O programa lê a primeira aba de uma exportação simples. A saída contém os valores da tabela e duas colunas adicionais. O original permanece intacto. Fórmulas, estilos, objetos e abas extras ficam no arquivo original. Para fórmulas em XLSX, o aplicativo lê o último resultado salvo pelo Excel. Os campos de CSV entram como texto.

## Como funciona a busca

```mermaid
flowchart TD
    A[Relatório mensal] --> B[Separar nomes distintos]
    B --> C[Consultar contatos por nome]
    C --> D{Um único cadastro exato?}
    D -->|Não| E[Marcar pendência]
    D -->|Sim| F{Número utilizável?}
    F -->|Sim| G[Sugerir celular ou telefone]
    F -->|Não| E
    E --> H[Gerar Excel na ordem dos pedidos]
    G --> H
```

- A busca compara o nome completo e ignora diferenças de caixa e espaços extras. Preserva acentos e sobrenomes.
- O cliente da API verifica as páginas de resultados antes de aceitar uma correspondência. Nomes repetidos, cadastros inativos e consultas incompletas ficam para revisão.
- O celular tem preferência. Se ele estiver ausente ou fora do formato aceito, o programa tenta o telefone. A validação de formato não confirma que o número está ativo.
- As consultas usam OAuth 2.0 e leitura de contatos. A aplicação envia o nome pesquisado ao ERP e mantém os valores dos pedidos no computador.

## Organização do código

| Arquivo | Responsabilidade |
| --- | --- |
| [api.py](busca_olist/api.py) | Login, paginação, limites de requisições e seleção do telefone |
| [relatorio.py](busca_olist/relatorio.py) | Leitura com openpyxl e xlrd, identificação de colunas e geração do XLSX |
| [fluxo.py](busca_olist/fluxo.py) | Execução em segundo plano, progresso e cancelamento |
| [gui.py](busca_olist/gui.py) | Interface em Tkinter |
| [demo.py](busca_olist/demo.py) | Pedidos e contatos fictícios para testar sem credenciais |

## Testes

No ambiente virtual, execute o comando abaixo.

```bash
python -m unittest discover -s tests -v
```

A [suíte de testes](tests/) cobre homônimos em páginas diferentes, renovação de sessão, limites de requisições, cancelamento, arquivos e preservação de pedidos repetidos. O teste de retorno do login usa uma porta local e uma resposta simulada. O teste de armazenamento de chaves depende do Windows.

O [fluxo do GitHub Actions](.github/workflows/testes.yml) está configurado para rodar os testes e a demonstração em Windows e Linux, com Python 3.11 e 3.13.

## Privacidade

Use apenas exportações autorizadas da loja. Guarde os relatórios fora da pasta do repositório. O arquivo `.gitignore` exclui planilhas e configurações locais comuns. Confira o conteúdo de cada commit. Para relatar um problema, reproduza-o com dados fictícios.

Este projeto é independente e não tem vínculo oficial com a Olist.

## Autoria e uso de IA

Identifiquei o problema na rotina de uma loja, levantei os campos disponíveis e defini o objetivo de eliminar a busca manual de telefones. Usei o ChatGPT com Codex para gerar a implementação em Python, os testes automatizados e a documentação.
