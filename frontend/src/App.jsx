import React, { useState, useRef } from "react";

export default function App() {
  const [apiKey, setApiKey] = useState("");

  // Estados para arquivos e resultados
  const [arquivo, setArquivo] = useState(null);
  const [transcricao, setTranscricao] = useState("");
  const [analise, setAnalise] = useState("");

  // Estados para a interface de "Pensamento" e Logs
  const [logs, setLogs] = useState([]);
  const [pensamento, setPensamento] = useState("");
  const [digitando, setDigitando] = useState(false);

  // Configuração dos Agentes (Visual)
  const agentes = [
    { nome: "Buscar", etapa: "BUSCA" },
    { nome: "Leitura de OCR", etapa: "OCR" },
    { nome: "Analista", etapa: "CONTEXTO" },
    { nome: "Estrategista", etapa: "GPT" },
    { nome: "Transcrever", etapa: "DOCS" },
    { nome: "Etapa final", etapa: "ODOO" },
  ];

  const pensamentos = {
    BUSCA: ["Buscando anexos...", "Organizando dados..."],
    OCR: ["Lendo documento...", "Extraindo texto..."],
    CONTEXTO: ["Interpretando caso...", "Estruturando dados..."],
    GPT: ["Pensando estratégia...", "Gerando argumento jurídico..."],
    DOCS: ["Escrevendo documento...", "Formatando texto..."],
    ODOO: ["Enviando ao sistema...", "Finalizando execução..."],
  };

  const [pipeline, setPipeline] = useState({
    BUSCA: "idle",
    OCR: "idle",
    CONTEXTO: "idle",
    GPT: "idle",
    DOCS: "idle",
    ODOO: "idle",
  });

  // Efeito de digitação na caixa de pensamento
  const digitarTexto = (texto) => {
    setDigitando(true);
    setPensamento("");
    let i = 0;
    const interval = setInterval(() => {
      setPensamento((prev) => prev + texto[i]);
      i++;
      if (i >= texto.length) {
        clearInterval(interval);
        setDigitando(false);
      }
    }, 20);
  };

  // Execução visual do pipeline
  const executarEtapa = async (etapa) => {
    setPipeline((prev) => ({ ...prev, [etapa]: "iniciando" }));
    const frase = pensamentos[etapa][Math.floor(Math.random() * 2)];
    digitarTexto(`${etapa} → ${frase}`);
    setLogs((prev) => [...prev, { etapa, mensagem: frase }]);
    await new Promise((r) => setTimeout(r, 800)); // Simulação de tempo
    setPipeline((prev) => ({ ...prev, [etapa]: "finalizado" }));
  };

  const rodarPipelineVisual = async () => {
    // Reseta o pipeline antes de rodar
    setPipeline({
      BUSCA: "idle", OCR: "idle", CONTEXTO: "idle",
      GPT: "idle", DOCS: "idle", ODOO: "idle",
    });
    for (let etapa of Object.keys(pipeline)) {
      await executarEtapa(etapa);
    }
  };

  // Função Principal de Envio (Híbrida para Transcrever ou Analisar)
  const executarIA = async (tipo) => {
    if (!apiKey.trim()) {
      alert("Informe sua chave de API Gemini antes de continuar.");
      return;
    }
    if (!arquivo) {
      alert("Selecione um arquivo primeiro");
      return;
    }

    setLogs([]);
    setTranscricao("");
    setAnalise("");

    // 1. Roda a animação dos agentes
    await rodarPipelineVisual();

    // 2. Prepara o envio para o Flask
    const formData = new FormData();
    formData.append("audio", arquivo);

    const rota = tipo === "transcrever" ? "transcrever" : "analisar";

    try {
      const res = await fetch(`http://127.0.0.1:5000/${rota}`, {
        method: "POST",
        headers: { "X-API-Key": apiKey },
        body: formData,
      });

      const data = await res.json();

      if (tipo === "transcrever") {
        setTranscricao(data.texto || "Nenhum texto retornado.");
      } else {
        setAnalise(data.analise || "Nenhuma análise gerada.");
      }
    } catch (error) {
      alert("Erro ao conectar com o servidor Flask.");
      console.error(error);
    }
  };

  return (
    <div style={{ display: "flex", minHeight: "100vh", background: "#F5EFE9", fontFamily: "sans-serif" }}>
      
      {/* SIDEBAR */}
      <aside style={{ width: 260, background: "#fff", padding: 20, borderRight: "1px solid #eee" }}>
        <h2 style={{ color: "#6F4226" }}>⚖️ Parada AI</h2>
        <p style={{ fontSize: "12px", color: "#999" }}>Sistema de Inteligência Jurídica</p>
        <div style={{ marginTop: 24 }}>
          <label style={{ fontSize: "12px", fontWeight: "bold", color: "#4A5568", display: "block", marginBottom: 6 }}>
            Chave API Gemini
          </label>
          <input
            type="password"
            placeholder="AIzaSy..."
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            style={{
              width: "100%",
              padding: "8px 10px",
              border: "1px solid #e2e8f0",
              borderRadius: 6,
              fontSize: "13px",
              boxSizing: "border-box",
              outline: "none",
            }}
          />
          <p style={{ fontSize: "11px", color: "#999", marginTop: 6, lineHeight: 1.4 }}>
            Sua chave não é enviada para nenhum servidor além do Gemini.
          </p>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main style={{ flex: 1, padding: 30, overflowY: "auto" }}>
        
        {/* HERO SECTION */}
        <div style={{
          background: "linear-gradient(135deg, #B67A4B, #9A623A)",
          color: "#fff",
          padding: "30px",
          borderRadius: 12,
          marginBottom: 20,
          boxShadow: "0 4px 15px rgba(0,0,0,0.1)"
        }}>
          <h1 style={{ margin: 0 }}>Análise de Audiências</h1>
          <p>Transcreva depoimentos ou gere relatórios estratégicos automaticamente.</p>
        </div>

        {/* AGENTES / PIPELINE VISUAL */}
        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Fluxo dos Agentes</h3>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            {agentes.map((a) => {
              const status = pipeline[a.etapa];
              return (
                <div key={a.etapa} style={{
                  padding: "10px 15px",
                  borderRadius: 10,
                  fontSize: "14px",
                  fontWeight: "bold",
                  transition: "all 0.3s",
                  background: status === "finalizado" ? "#e6fffa" : "#fff",
                  color: status === "finalizado" ? "#2c7a7b" : "#666",
                  border: `2px solid ${
                    status === "iniciando" ? "#f6ad55" : status === "finalizado" ? "#38b2ac" : "#edf2f7"
                  }`
                }}>
                  {status === "finalizado" ? "✅ " : status === "iniciando" ? "⚙️ " : ""}
                  {a.nome}
                </div>
              );
            })}
          </div>
        </div>

        {/* CAIXA DE PENSAMENTO (O QUE A IA ESTÁ FAZENDO) */}
        <div style={thinkingBox}>
          <span style={{ fontSize: "20px" }}>💭</span> {pensamento || "Aguardando comando..."}
          {digitando && <span className="blink">|</span>}
        </div>

        {/* ÁREA DE UPLOAD */}
        <div style={card}>
          <label style={upload}>
            <span style={{ fontSize: "30px" }}>📂</span>
            <br />
            <strong>Clique para selecionar o áudio ou vídeo da audiência</strong>
            <input
              type="file"
              accept="audio/*,video/*"
              hidden
              onChange={(e) => setArquivo(e.target.files[0])}
            />
          </label>
          {arquivo && (
            <div style={{ marginTop: 15, padding: "10px", background: "#f8f9fa", borderRadius: "8px", border: "1px solid #eee" }}>
              📎 <strong>Arquivo selecionado:</strong> {arquivo.name}
            </div>
          )}
        </div>

        {/* BOTÕES DE AÇÃO */}
        <div style={{ display: "flex", gap: 15, marginBottom: 20 }}>
          <button style={btn} onClick={() => executarIA("transcrever")}>
            📝 Iniciar
          </button>
          
          <button style={{ ...btn, background: "#2D3748" }} onClick={() => executarIA("analisar")}>
            🔍 Analisar Estrategicamente
          </button>
        </div>

        {/* RESULTADO DA TRANSCRIÇÃO */}
        {transcricao && (
          <div style={card}>
            <h3>Transcrição Detalhada</h3>
            <textarea style={textarea} value={transcricao} readOnly />
          </div>
        )}

        {/* RESULTADO DA ANÁLISE (FORMATADO) */}
        {analise && (
          <div style={card}>
            <h3>Relatório de Análise Jurídica</h3>
            <div style={{ 
              whiteSpace: "pre-wrap", 
              backgroundColor: "#fcfcfc", 
              padding: "20px", 
              borderRadius: "8px", 
              border: "1px solid #e2e8f0",
              lineHeight: "1.6",
              color: "#2d3748"
            }}>
              {analise}
            </div>
          </div>
        )}

        {/* LOGS DE EXECUÇÃO */}
        {logs.length > 0 && (
          <details style={{ marginTop: 20, color: "#718096" }}>
            <summary style={{ cursor: "pointer" }}>Ver logs técnicos do processo</summary>
            <div style={{ padding: 10, fontSize: "12px", fontFamily: "monospace" }}>
              {logs.map((l, i) => (
                <div key={i}>[{l.etapa}] {l.mensagem}</div>
              ))}
            </div>
          </details>
        )}

      </main>

      {/* ANIMAÇÃO DO CURSOR */}
      <style>{`
        .blink { animation: blink 1s infinite; }
        @keyframes blink { 50% { opacity: 0; } }
      `}</style>
    </div>
  );
}

// Estilos Constantes
const card = {
  background: "#fff",
  padding: 20,
  borderRadius: 12,
  marginBottom: 20,
  boxShadow: "0 2px 4px rgba(0,0,0,0.05)"
};

const thinkingBox = {
  background: "#fff",
  padding: 20,
  borderLeft: "5px solid #B67A4B",
  borderRadius: "4px 12px 12px 4px",
  marginBottom: 20,
  fontSize: "18px",
  fontWeight: "500",
  color: "#4A5568",
  minHeight: "27px"
};

const upload = {
  display: "block",
  border: "2px dashed #B67A4B",
  padding: 40,
  cursor: "pointer",
  borderRadius: 12,
  textAlign: "center",
  color: "#B67A4B",
  transition: "background 0.2s",
  ":hover": { background: "#fffaf5" }
};

const btn = {
  background: "#B67A4B",
  color: "#fff",
  padding: "12px 24px",
  border: "none",
  borderRadius: 8,
  cursor: "pointer",
  fontWeight: "bold",
  fontSize: "16px",
  boxShadow: "0 4px 6px rgba(0,0,0,0.1)",
  transition: "transform 0.1s"
};

const textarea = {
  width: "100%",
  height: 250,
  marginTop: 10,
  padding: 15,
  borderRadius: 8,
  border: "1px solid #e2e8f0",
  fontFamily: "inherit",
  fontSize: "14px",
  backgroundColor: "#f8fafc"
};