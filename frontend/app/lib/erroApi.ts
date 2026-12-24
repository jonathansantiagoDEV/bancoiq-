// Mensagem de erro da API sempre legível em português.
// O backend pode devolver `detail` como texto (erro nosso, já em PT)
// ou como lista de validação (422 do framework, em inglês e com
// objetos) — jogar a lista direto num Error mostrava
// "[object Object]" para o aluno. Texto nosso passa; o resto vira
// a mensagem de reserva de quem chamou.
export function mensagemErro(detail: unknown, reserva: string): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  return reserva;
}
