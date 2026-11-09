"""Notas fiscais e comprovantes do dono (F1.7): ler, conferir por código, guardar e montar o pacote do contador.

- `xml_reader`: NF-e 4.00 (e NFC-e, o mesmo leiaute) e NFS-e do padrão nacional, lidas por código com `defusedxml`
  (XML com DTD ou entidades é recusado). É o documento fiscal: exato e de graça.
- `ai_reader`: foto ou PDF pela tarefa `doc_extract` (Haiku 5.5), com saída estruturada; se a conferência por código
  falhar, tenta de novo no Sonnet 5.5.
- `validation` e `checks`: chave de acesso (44 posições, dígito verificador módulo 11), CNPJ (também o alfanumérico)
  e CPF, somas e coerência entre a chave e os campos. O que não confere vira "Confira" para o dono.
- `documents`: o serviço das rotas (enviar, listar por mês, conferir, apagar, pacote do contador, parcelas).

Nada incerto é guardado como conferido sem o ok do dono. A empresa vem sempre da sessão de quem chama.
"""
