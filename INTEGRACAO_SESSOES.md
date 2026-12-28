# Sessões v4.0 e identidades v3.2

O contrato segue o commit `0247220`. Antes da primeira seleção, chamar
`database.materias.migrar_identidades(conexao)` sem transação ativa. Enquanto
essa função não existir na branch, `database/identidades_sessoes.py` fornece
a mesma migração. A primeira execução cria uma cópia SQLite verificada
ao lado do banco (`*-pre-qa01-*.db`). Reserve espaço, proteja a cópia e
encerre outros gravadores antes de atualizar. A cópia precede a migração
de identidades e pode já conter as tabelas de sessões.

Manter uma única tabela `materia_cadastros`, com `cadastro INTEGER PRIMARY
KEY AUTOINCREMENT`, vínculo único por `materia_id` e os gatilhos
`materia_novo_cadastro` e `materia_fim_cadastro`. Não reinicializar a sequência
nem reconstruir identidades. Após restauração do banco, reiniciar todas as
sessões Streamlit para invalidar seleções antigas. A tela chama `opcoes()`
antes de `iniciar(materia_id, cadastro)`. A confirmação usa o par exibido
e a gravação exige que ambos coincidam na mesma transação.

Após integrar a v3.2, remover a cópia de compatibilidade e importar a função
oficial diretamente. Validar as duas ordens de migração em cópias temporárias,
a manutenção dos números de cadastro e as suítes de transferência e sessões.
As sessões abertas e isoladas mantêm a referência à matéria e podem impedir
exclusão ou transferência com exclusão. Revisar esse fluxo na integração.

## Integridade temporal

Os tempos são milissegundos Unix não negativos convertíveis para a hora local
do servidor. A próxima sessão só começa a partir do último término, inclusive
quando a anterior terminou pausada. Um retrocesso incompatível bloqueia a
gravação. Corrigir o relógio e repetir a ação. Um avanço do relógio pode
parecer estudo real, especialmente entre reinícios.

O isolamento exige ação explícita e conserva os dados para revisão. Não
reabrir uma versão antiga da aplicação sobre um banco com sessões isoladas,
pois ela não conhece o filtro do índice de sessão aberta. Não há reparo
automático. Datas inválidas no histórico suspendem os indicadores, assim como
trechos sobrepostos na janela consultada. Um término histórico inválido é
identificado por número, matéria e valor original. Quando o início é válido,
os trechos são válidos, terminam antes ou no início da próxima sessão e somam
a duração registrada, o cronômetro pode continuar. O instante exato de
finalização após uma pausa não pode ser reconstruído pelos trechos.

Em Sessões, o botão de isolamento histórico marca apenas o registro indicado,
preserva os valores e o retira dos totais. Os trechos continuam protegidos
contra sobreposição mesmo após isolamento. Um término válido futuro, trechos
conflitantes ou evidência insuficiente bloqueiam gravações inseguras. Preservar
o banco e investigar em cópia isolada.

## Regressão em SQLite temporário

Execute `python -B -m pytest tests/test_sessoes.py -v` e depois
`python -B -m pytest -q`. Os casos `v401`, `v402` e `v403` cobrem as três
ocorrências da auditoria. O AppTest carrega o aplicativo com o caminho do
banco substituído pelo arquivo temporário antes da primeira execução.
