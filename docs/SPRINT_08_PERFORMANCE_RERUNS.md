# Sprint 08 — Performance e isolamento de interações Mobile

**Status:** implementação local concluída e ampliada; validação manual no Streamlit Cloud após deploy pendente
**Data inicial:** 28 de novembro de 2026
**Última atualização:** 02 de dezembro de 2026
**Escopo:** execução dos principais fluxos da interface Mobile, histórico de transações, Recorrências, barra lateral e geração de backup
**Banco de dados:** nenhuma alteração; nenhuma migration

---

## 1. Diagnóstico baseado em produção

A instrumentação foi executada no Streamlit Community Cloud. Os registros enviados mostraram:

| Etapa | Faixa observada |
|---|---:|
| Rerun completo | 1.828–4.062 ms |
| Sincronização de recorrências | 211–705 ms |
| Consulta paginada do histórico | 806–1.240 ms |
| Indicadores financeiros | 87–1.558 ms |
| Renderização da Timeline | 475–614 ms |
| Barra lateral | 945–1.361 ms |
| Formulário de Nova Transação | 0,29–15,25 ms |

Os tempos são observações do lote de logs recebido, não médias controladas.

### Causa comprovada: backup durante o rerun

`render_mobile_tools()` chamava `gerar_backup_transacoes()` diretamente durante a renderização. A função consultava todo o histórico por `database.carregar_historico_completo()` e serializava o CSV.

O bloco estava dentro de `st.expander("Ferramentas")`. O conteúdo Python de um expander é executado no rerun mesmo quando ele está visualmente fechado. Assim, uma interação não relacionada podia provocar uma nova consulta completa apenas para preparar um backup que o usuário não solicitou.

A consulta paginada adicional de aproximadamente 0,8 s ocorria imediatamente antes do fim da renderização da barra lateral. A combinação entre ordem de execução, medição da barra lateral e implementação do backup confirma a origem.

### Causa estrutural: rerun amplo para interações locais

O formulário de Nova Transação e a Timeline eram renderizados no fluxo principal. Os controles desses componentes provocavam reruns do script inteiro, refazendo sincronização de recorrências, métricas, barra lateral e demais componentes antes de concluir a interação.

O formulário em si consumia poucos milissegundos. Portanto, o atraso percebido não estava no código de montagem do formulário, mas no trabalho periférico repetido.

### Custo remanescente em reruns completos

A sincronização de recorrências ainda consulta as regras e tenta materializar as ocorrências elegíveis quando há rerun completo na competência atual. Esse comportamento foi preservado nesta etapa para não alterar o lifecycle de recorrências sem uma validação específica. Interações dentro dos novos fragmentos deixam de acionar essa rotina.

---

## 2. Alterações implementadas

### 2.1 Fragmento do formulário de transação

`render_mobile_transaction_form()` passou a usar `st.fragment`.

Abrir/fechar o formulário e alterar campos devem reexecutar somente o fragmento. Após persistência bem-sucedida, o `st.rerun()` existente continua solicitando o rerun completo para atualizar indicadores e histórico.

### 2.2 Fragmento da Timeline

`render_mobile_transaction_list()` passou a usar `st.fragment`.

Filtros internos, expansão de cartões e ações Editar, Excluir e Duplicar passam a ocorrer no limite local da Timeline. A confirmação de operações que alteram dados continua provocando rerun completo.

### 2.3 Backup sob demanda

A geração do backup foi removida da renderização passiva do expander.

Novo fluxo:
1. Usuário solicita **Gerar backup**.
2. A aplicação consulta o histórico e prepara o CSV.
3. O download aparece somente após a preparação bem-sucedida.
4. O download usa `on_click="ignore"`, evitando um rerun apenas para baixar.
5. O snapshot preparado é descartado no próximo rerun da aplicação, evitando reutilizar um arquivo antigo após outras interações.

O tratamento de falha e o comportamento para histórico vazio foram preservados.

---

## 3. Compatibilidade e riscos

- O projeto fixa Streamlit 1.56.0, versão que oferece `st.fragment` e geração de downloads sob demanda.
- Na implementação inicial dos itens 2.1 a 2.3, Services, persistência, Supabase, regras de domínio e contrato financeiro não foram alterados. Uma extensão posterior acrescentou instrumentação e inicialização tardia do cliente, documentadas na seção 6.
- Não houve consulta, escrita, migration ou alteração no banco de produção durante esta implementação.
- A suíte AppTest exercita o fluxo funcional, mas não comprova o tempo de rerun parcial no navegador. A confirmação de isolamento deverá ser feita no Streamlit Cloud após o deploy.
- A criação, edição, duplicação e exclusão devem continuar solicitando atualização completa somente após a persistência confirmada.

---

## 4. Critérios de validação após deploy

1. Abrir Nova Transação deve gerar `[PERF] etapa=ui.formulario_transacao` sem uma nova medição `app.rerun_completo` causada pelo clique.
2. Abrir um cartão e clicar em Editar, Excluir ou Duplicar deve gerar `[PERF] etapa=ui.timeline_renderizar` sem repetir sincronização, métricas ou renderização da barra lateral.
3. Confirmar uma alteração persistida deve provocar rerun completo e atualizar os indicadores.
4. Uma abertura normal do app ou uma interação fora dos fragmentos não deve gerar consulta paginada do histórico pela barra lateral.
5. A consulta para backup deve acontecer somente após clicar em **Gerar backup**.
6. Validar também a integridade do arquivo baixado com o fluxo de restauração em ambiente de testes, sem executar restauração em produção.

---

## 5. Próxima investigação

Após a validação manual, comparar os novos logs com a linha de base. Se o rerun completo continuar lento em filtros de competência ou ações da barra lateral, avaliar separadamente a frequência da sincronização de recorrências, o cache das regras e a renderização de indicadores. Não alterar o lifecycle de recorrências sem testes específicos para criação, edição, pausa, reativação e materialização idempotente.

---

## 6. Extensão implementada após a primeira etapa

A evolução posterior ampliou o isolamento de interações para outros fluxos Mobile:

- `components/mobile.py` encapsula as áreas de Ações de transações, Ferramentas e Dívidas Informais em fragmentos independentes da renderização principal.
- `components/mobile_recurrences.py` isola o formulário e a listagem/gestão de Recorrências em fragmentos próprios. Filtros e ações administrativas locais não precisam reconstruir a aplicação inteira; persistências bem-sucedidas continuam solicitando atualização completa quando necessário.
- `services/performance.py` agrupa duração, resultado, chamadas reais ao Supabase e cálculos relevantes por interação. A contagem usa um `ContextVar` para manter contexto em chamadas aninhadas e não registra argumentos nem conteúdo financeiro.
- `services/supabase_client.py` inicializa o cliente apenas no primeiro acesso ao banco e envolve os builders de `table`/`rpc` para contar execuções efetivas de `execute()`.

A extensão está coberta pelos testes Mobile e de fronteira de leitura. A suíte automatizada não comprova, por si só, a redução real de latência no navegador/Cloud. Por isso, os critérios de validação manual após deploy permanecem pendentes.