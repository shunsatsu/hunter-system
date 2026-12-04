# Backup e restauração

## Onde ficam

`%LOCALAPPDATA%\HunterSystem\data\backups\`

Nome do arquivo: `system-AAAAMMDD-HHMMSS-<motivo>.zip` (horário local).

| Motivo | Quando acontece | Apagado automaticamente? |
|---|---|---|
| `manual` | Botão **Criar backup agora** | Nunca |
| `auto` | Ao abrir o Sistema, se o último automático tiver mais de 24 h | Sim, além do limite de retenção |
| `pre-migration` | Antes de atualizar a estrutura de um banco existente | Nunca |
| `pre-restore` | Antes de toda restauração | Nunca |

## Conteúdo de um backup

```
manifest.json     formato, data (UTC), motivo, versão do app e do banco, installation_id, SHA-256 de cada arquivo
system.db         cópia feita com a API de backup do SQLite (segura com o banco aberto)
attachments/...   anexos
```

Antes de gravar, a cópia do banco passa por `PRAGMA integrity_check`. O zip é montado num arquivo temporário e só então movido para a pasta de backups. Um backup interrompido nunca aparece pela metade.

## Validação (antes de qualquer restauração)

1. É um zip legível, e o CRC de todos os arquivos confere.
2. Nenhum caminho perigoso (absoluto, `..`, `\`, `:`) nem arquivo fora de `system.db` / `attachments/`.
3. O manifesto é válido, e o conteúdo do zip é **exatamente** o listado nele.
4. O SHA-256 de cada arquivo confere.
5. O banco passa em `integrity_check` e `foreign_key_check`.
6. A versão do banco confere com o manifesto e não é mais nova que o app.

Se qualquer item falhar, **nada** dos dados atuais é tocado.

## Restauração

1. Validação completa (acima).
2. Backup de segurança `pre-restore` do estado atual.
   - Se o banco atual estiver danificado e esse backup não puder ser feito, os arquivos antigos são movidos para `backups\replaced-<data>\` em vez de apagados.
3. Extração para uma pasta temporária.
4. Troca de arquivos (banco, `-wal`, `-shm` e anexos). Se a troca falhar no meio, ela é desfeita.
5. Migração do banco restaurado, se for de versão anterior.
6. Registro `backup.restored` na auditoria.

Pela interface, a restauração sempre pede confirmação e informa a data, a versão e o número de anexos do backup.

## Banco danificado na inicialização

Se o `quick_check` falhar ao abrir, o Sistema oferece escolher um backup para restaurar. Se você recusar, o app mostra o erro e não altera o banco.
