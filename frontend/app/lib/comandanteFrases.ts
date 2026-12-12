// Frases complementares do Modo Comandante. As falas do treino são a
// biblioteca oficial do Comandante Zero (comandanteZeroFalas.ts); aqui
// ficam o teste de voz, a apresentação com a voz real do John e a
// reação única no resultado do simulado (durante a prova, silêncio).

// Áudio pré-gravado para o botão "Testar voz" (voz masculina grave).
export const AUDIO_TESTE_COMANDANTE = "/comandante-voz/teste.mp3";

// Voz real do John: apresentação do "Comandante Zero" e início da
// "Operação DPE-PB", gravada por ele e tratada (corte de silêncio,
// normalização e compressão leve). Toca só quando ele toca no botão.
export const AUDIO_COMANDANTE_ZERO = "/comandante-voz/comandante-zero.mp3";

// Reação única no resultado do simulado (durante a prova, silêncio).
export function fraseSimulado(nota: number): string {
  if (nota >= 85) return `NOTA ${nota}! ISSO É PADRÃO APROVAÇÃO, SOLDADO! Mantém esse ritmo até fevereiro!`;
  if (nota >= 70) return `NOTA ${nota}! Tá no caminho certo, SOLDADO! Agora ataca os assuntos fracos e sobe mais!`;
  if (nota >= 55) return `NOTA ${nota}. Nem bom, nem desastre, SOLDADO. Os erros já estão na revisão: é lá que a nota sobe!`;
  if (nota >= 40) return `NOTA ${nota}?! SOLDADO, a gente precisa conversar... com o gabarito comentado. Revisa os erros e volta mais forte!`;
  return `NOTA ${nota}. Respira, SOLDADO. Simulado ruim hoje é melhor que surpresa na prova. Revisão espaçada neles, um dia de cada vez!`;
}

// Áudio gravado da faixa de nota do simulado (versão genérica, sem o
// número da nota — a tela mostra a frase completa com a nota).
export function audioSimulado(nota: number): string {
  if (nota >= 85) return "/comandante-voz/simulado-85.mp3";
  if (nota >= 70) return "/comandante-voz/simulado-70.mp3";
  if (nota >= 55) return "/comandante-voz/simulado-55.mp3";
  if (nota >= 40) return "/comandante-voz/simulado-40.mp3";
  return "/comandante-voz/simulado-00.mp3";
}
