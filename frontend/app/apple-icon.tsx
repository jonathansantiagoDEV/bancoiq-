import { ImageResponse } from "next/og";
import { LOGO_180_PNG } from "./lib/logoIcone";

// Apple touch icon (180) do logo premium: iOS nao usa SVG aqui.
export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(
    <img src={LOGO_180_PNG} width={180} height={180} alt="" />,
    { ...size },
  );
}
