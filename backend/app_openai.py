# -*- coding: utf-8 -*-

# =====================================================
# 🔹 CORE
# =====================================================
import os
import io
import time
import re
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from pydub import AudioSegment

# =====================================================
# 🔹 OPENAI
# =====================================================
from openai import OpenAI

# =====================================================
# 🔹 INIT
# =====================================================
load_dotenv()

app = Flask(__name__)
CORS(app)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# =====================================================
# 🔹 PROMPT JURÍDICO
# =====================================================
PROMPT_ANALISE_AUDIENCIA = """
Aja como um advogado sênior especialista em Direito do Trabalho.

Sua resposta deve seguir EXATAMENTE o formato abaixo, sem variações.

========================
REGRAS OBRIGATÓRIAS
========================
1. TODAS as respostas devem começar com "Sim" ou "Não".
2. A explicação deve obrigatoriamente vir na linha imediatamente abaixo.
3. Nunca deixe pergunta sem resposta.
4. Não inventar informações.
5. Não transcrever trechos da audiência.
6. Não mencionar que é advogado.
7. Não usar textos longos — seja objetivo.

========================
REGRAS ESPECÍFICAS (CRÍTICAS)
========================
- Se o preposto NÃO foi ouvido:
  → Responder "Não"
  → Explicação: "Preposto não foi ouvido."

- Se NÃO existir testemunha:
  → Responder "Não"
  → Explicação: "Não houve oitiva."

- Se NÃO houver informação suficiente:
  → Responder "Não"
  → Explicação: "Não identificado."

========================
FORMATO DA RESPOSTA
========================

### BLOCO 1 — PREPOSTO
O preposto demonstrou conhecer a função e a rotina do reclamante?
Resposta: 

O preposto respondeu às perguntas com segurança e objetividade?
Resposta:

O preposto apresentou contradição relevante durante o depoimento?
Resposta:

Avaliação geral do depoimento do preposto (foi favorável à empresa?):
Resposta:

### BLOCO 2 — TESTEMUNHA DA EMPRESA
Existe testemunha da empresa?
Resposta:

A testemunha respondeu com segurança e coerência?
Resposta:

### BLOCO 3 — TESTEMUNHA DO RECLAMANTE
Existe testemunha do reclamante?
Resposta:

O depoimento foi favorável à empresa?
Resposta:

### BLOCO 4 — RESULTADO DA AUDIÊNCIA
A prova oral favoreceu a empresa?
Resposta:

O risco do processo aumentou?
Resposta:

========================
REGRAS DE CONSISTÊNCIA
========================

- Se "testemunha_empresa_existe = Não"
  → "testemunha_empresa_segura" deve ser "Não"

- Se "testemunha_reclamante_existe = Não"
  → "depoimento foi favorável" deve ser "Não"

- Se NÃO houve prova relevante
  → "prova favoreceu empresa" deve ser "Não"

- Se prova favoreceu empresa
  → risco NÃO pode ser "Sim"

========================
REGRA FINAL
========================

Respeite exatamente o formato. Não adicione comentários extras.
""".strip()

# =====================================================
# 🔹 RETRY
# =====================================================
def chamar_openai_com_retry(func, max_retries=3):
    for i in range(max_retries):
        try:
            return func()
        except Exception as e:
            if i < max_retries - 1:
                tempo = (i + 1) * 3
                print(f"⚠️ Tentativa {i+1}/{max_retries} falhou. Aguardando {tempo}s...")
                time.sleep(tempo)
            else:
                raise e

# =====================================================
# 🔹 CONVERSÃO DE ÁUDIO
# =====================================================
def converter_para_mp3(file_bytes, mimetype) -> bytes:
    formato = "mp4" if "mp4" in mimetype else mimetype.split("/")[-1]
    audio = AudioSegment.from_file(io.BytesIO(file_bytes), format=formato)
    buffer = io.BytesIO()
    audio.export(buffer, format="mp3")
    return buffer.getvalue()

# =====================================================
# 🔹 FUNÇÃO: TRANSCRIÇÃO
# =====================================================
def transcrever_audio_openai(file_bytes):
    with open("temp_audio.mp3", "wb") as f:
        f.write(file_bytes)

    def call():
        return client.audio.transcriptions.create(
            file=open("temp_audio.mp3", "rb"),
            model="gpt-4o-mini-transcribe"
        )

    response = chamar_openai_com_retry(call)
    return response.text

# =====================================================
# 🔹 FUNÇÃO: CHAT
# =====================================================
def gerar_resposta(prompt, model="gpt-4o-mini"):
    def call():
        return client.responses.create(
            model=model,
            input=prompt
        )

    response = chamar_openai_com_retry(call)
    return response.output_text

# =====================================================
# 🔹 ROTA 1 — TRANSCRIÇÃO
# =====================================================
@app.route('/transcrever', methods=['POST'])
def transcrever():
    if 'audio' not in request.files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    arquivo = request.files['audio']
    mimetype = arquivo.mimetype or "audio/mp3"
    file_bytes = arquivo.read()

    try:
        if "mp4" in mimetype or "video" in mimetype:
            file_bytes = converter_para_mp3(file_bytes, mimetype)

        texto = transcrever_audio_openai(file_bytes)

        return jsonify({"texto": texto})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =====================================================
# 🔹 ROTA 2 — CHAT
# =====================================================
@app.route('/perguntar', methods=['POST'])
def perguntar():
    body = request.get_json()
    transcricao = body.get("transcricao", "")
    historico = body.get("historico", [])

    if not transcricao or not historico:
        return jsonify({"error": "Dados insuficientes"}), 400

    pergunta_atual = historico[-1]["content"]

    prompt = f"""
Contexto da audiência:
{transcricao}

Pergunta:
{pergunta_atual}
"""

    try:
        resposta = gerar_resposta(prompt, model="gpt-4o-mini")
        return jsonify({"resposta": resposta})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =====================================================
# 🔹 ROTA 3 — ANÁLISE JURÍDICA
# =====================================================
@app.route('/analisar', methods=['POST'])
def analisar():
    if 'audio' not in request.files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    arquivo = request.files['audio']
    mimetype = arquivo.mimetype or "audio/mp3"
    file_bytes = arquivo.read()

    try:
        # 1. Converter se necessário
        if "mp4" in mimetype or "video" in mimetype:
            file_bytes = converter_para_mp3(file_bytes, mimetype)

        # 2. Transcrever
        texto = transcrever_audio_openai(file_bytes)

        # 3. Analisar
        prompt = f"{PROMPT_ANALISE_AUDIENCIA}\n\nContexto:\n{texto}"

        analise = gerar_resposta(prompt, model="gpt-4.1")

        return jsonify({
            "transcricao": texto,
            "analise": analise
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =====================================================
# 🔹 RUN
# =====================================================
if __name__ == '__main__':
    app.run(port=5000, debug=True)