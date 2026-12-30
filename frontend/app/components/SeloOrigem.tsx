"use client";

// Selo de origem da questão, visível em TODA exibição (sessão embaralhada,
// quadro de erros, revisão, resultado, simulado, acervo): o John precisa
// saber, olhando a questão, se ela caiu em prova oficial FCC ou se é
// inédita/material dele — termômetro da banca × treino de conteúdo.
//
// Formatos:
//   oficial  -> "OFICIAL FCC • 2023 • TRT18 • nível médio" (só o que existir)
//   inédita  -> "INÉDITA"
//   material -> "MEU MATERIAL"
//   sem fonte-> "ORIGEM NÃO CLASSIFICADA" (selo neutro explícito: melhor
//               admitir que não sabe do que o John confundir com oficial;
//               acontece com material importado sem etiqueta de tipo)
//
// Cores distintas por origem, legíveis no claro e no escuro: as classes
// .selo-origem-* vivem no globals.css (o tema escuro do site remapeia por
// CSS, não por variantes dark: do Tailwind).

export type OrigemQuestao = {
  fonte?: string | null;
  exam_board?: string | null;
  banca?: string | null;
  year?: number | null;
  ano?: number | null;
  orgao?: string | null;
  nivel?: string | null;
};

const nivelLabel = (n?: string | null) =>
  n === "medio" ? "nível médio" : n === "superior" ? "nível superior" : "";

export function textoSeloOrigem(x: OrigemQuestao): string {
  if ((x.fonte === "oficial" || x.fonte === "oficial_fcc")) {
    const ano = x.year ?? x.ano;
    return ["OFICIAL" + ((x.exam_board || x.banca) ? " " + (x.exam_board || x.banca) : ""),
      ano ? String(ano) : "", x.orgao || "", nivelLabel(x.nivel)]
      .filter(Boolean).join(" • ");
  }
  if (x.fonte === "gerada_ia") return "GERADA POR IA";
  if (x.fonte === "gerada_spider") return "GERADA PELO SPIDER";
  if (x.fonte === "inedita") return "INÉDITA";
  if ((x.fonte === "material" || x.fonte === "material_john")) return "MEU MATERIAL";
  return "ORIGEM NÃO CLASSIFICADA";
}

export function classeSeloOrigem(x: OrigemQuestao): string {
  if ((x.fonte === "oficial" || x.fonte === "oficial_fcc")) return "selo-origem selo-origem-oficial";
  if (x.fonte === "gerada_ia" || x.fonte === "gerada_spider") return "selo-origem selo-origem-inedita";
  if (x.fonte === "inedita") return "selo-origem selo-origem-inedita";
  if ((x.fonte === "material" || x.fonte === "material_john")) return "selo-origem selo-origem-material";
  return "selo-origem selo-origem-nao-classificada";
}

const TITULO: Record<string, string> = {
  oficial: "Questão de prova oficial — já caiu em concurso",
  oficial_fcc: "Questão de prova oficial — já caiu em concurso",
  inedita: "Questão inédita, criada para treino — não caiu em prova",
  gerada_ia: "Questão gerada por IA dos artigos selecionados — não é oficial, não caiu em prova",
  gerada_spider: "Questão gerada pelo Spider dos artigos selecionados — não é oficial, não caiu em prova",
  material: "Questão do seu material importado",
  material_john: "Questão do seu material importado",
};

export default function SeloOrigem({ questao, className = "" }:
  { questao: OrigemQuestao; className?: string }) {
  return (
    <span className={`${classeSeloOrigem(questao)} ${className}`.trim()}
      title={TITULO[questao.fonte || ""] || "Origem não classificada — não dá para saber se é oficial"}>
      {textoSeloOrigem(questao)}
    </span>
  );
}
