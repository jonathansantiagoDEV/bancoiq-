import { ImageResponse } from "next/og";
import { LOGO_512_PNG } from "../lib/logoIcone";

// Icone PWA 192 gerado do logo existente (sem redesenhar): o manifest
// precisa de PNG 192 + 512 para o Android montar o icone instalado.
export function GET() {
  return new ImageResponse(
    <img src={LOGO_512_PNG} width={192} height={192} alt="" />,
    { width: 192, height: 192 },
  );
}
