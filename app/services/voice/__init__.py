"""A voz do dono (F1.6): o navegador grava, o transcritor devolve o texto em pt-BR e o texto entra na conversa de sempre.

O Claude não recebe áudio. O áudio nunca é guardado (nem em disco, nem no banco, nem no log); o que fica gravado é
quantos segundos de voz a empresa usou no mês. Sem DEEPGRAM_API_KEY a voz fica desligada e o painel nem mostra o
microfone.

- `stt`: a interface `SpeechToText`, o resultado e os erros, iguais para qualquer fornecedor.
- `deepgram`: o Deepgram Nova-3 em pt-BR (o único fornecedor da Fase 1).
- `fake`: um transcritor de mentira, para os testes.
- `keyterms`: as palavras da empresa que ajudam a acertar nomes, tiradas do Cérebro (nunca nomes de clientes).
- `transcription`: franquia de voz do mês e a chamada ao transcritor.
- `messages`: a marca "por voz" nas mensagens do dono.
"""
