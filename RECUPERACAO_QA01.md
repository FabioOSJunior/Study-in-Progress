# Migração de matérias e recuperação do QA-01

Antes de atualizar, encerre as sessões Streamlit e os demais gravadores. Reserve espaço para uma cópia completa e guarde uma cópia externa protegida. A primeira listagem da tela de matérias ou tentativa de cadastro inicia a migração. Não é necessário executar o script de criação de tabelas.

Com BEGIN IMMEDIATE, o aplicativo cria uma cópia SQLite ao lado do banco, com nome terminando em -pre-qa01-<identificador>.db. A cópia inclui as transações confirmadas no WAL. O aplicativo exige integrity_check igual a ok antes de criar a tabela de identidades e os gatilhos. Uma falha reverte a transação. Não confie apenas na existência do arquivo de backup, pois uma cópia interrompida pode estar incompleta.

## Recuperação

1. Interrompa o aplicativo e feche todas as conexões. Preserve o banco atual e seus arquivos -wal e -shm juntos em local separado. Registre as gravações posteriores à migração que precisarão ser conciliadas.
2. Escolha a cópia anterior à atualização. Trabalhe em uma duplicata em pasta isolada. Verifique PRAGMA integrity_check (ok), PRAGMA foreign_key_check (sem linhas), contagens e amostras de matérias, tarefas e planejamentos, quando presentes.
3. Teste a duplicata com a versão anterior em ambiente isolado. Antes de substituir o banco ativo, concilie alterações posteriores ao backup e obtenha autorização. Nunca misture o banco restaurado com arquivos WAL ou SHM da versão posterior.
4. Com o serviço parado e o conjunto atual preservado, instale a cópia validada no caminho configurado. Reinicie com sessões novas para descartar confirmações antigas. Confira as listagens e os vínculos antes de liberar gravações. Ao usar novamente a versão corrigida, a migração será reaplicada.
