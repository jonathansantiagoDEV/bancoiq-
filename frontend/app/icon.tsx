import { ImageResponse } from "next/og";
import { LOGO_512_PNG } from "./lib/logoIcone";

// Icone do aplicativo/site (512) gerado do logo premium aprovado.
export const size = { width: 512, height: 512 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    <img src={LOGO_512_PNG} width={512} height={512} alt="" />,
    { ...size },
  );
}
