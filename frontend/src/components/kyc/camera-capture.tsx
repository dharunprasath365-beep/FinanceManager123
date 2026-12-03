"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

export function CameraCapture({
  disabled,
  onCapture,
}: {
  disabled?: boolean;
  onCapture: (file: File, capturedAt: string) => void;
}) {
  const t = useTranslations("kyc");
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [active, setActive] = useState(false);
  const [captured, setCaptured] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setActive(false);
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  async function startCamera() {
    setError(null);
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("unsupported");
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      setActive(true);
      requestAnimationFrame(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          void videoRef.current.play();
        }
      });
    } catch {
      setError(t("cameraDenied"));
    }
  }

  function capture() {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !video.videoWidth) return;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d")?.drawImage(video, 0, 0);
    setCaptured(canvas.toDataURL("image/jpeg", 0.9));
    stopCamera();
  }

  function confirm() {
    if (!captured) return;
    const binary = atob(captured.split(",")[1]);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    const file = new File([bytes], "live-photo.jpg", { type: "image/jpeg" });
    onCapture(file, new Date().toISOString());
    setCaptured(null);
  }

  return (
    <div className="space-y-3">
      <canvas ref={canvasRef} className="hidden" />
      {!active && !captured && (
        <Button type="button" variant="outline" disabled={disabled} onClick={() => void startCamera()}>
          {t("startCamera")}
        </Button>
      )}
      <video
        ref={videoRef}
        autoPlay
        playsInline
        muted
        className={`w-full max-w-md rounded-lg border bg-black ${active && !captured ? "block" : "hidden"}`}
      />
      {captured && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={captured} alt="Captured preview" className="w-full max-w-md rounded-lg border" />
      )}
      {active && !captured && (
        <Button type="button" onClick={capture}>
          {t("capture")}
        </Button>
      )}
      {captured && (
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setCaptured(null);
              void startCamera();
            }}
          >
            {t("retake")}
          </Button>
          <Button type="button" onClick={confirm}>
            {t("confirmPhoto")}
          </Button>
        </div>
      )}
      {error && <p className="text-sm text-destructive">{error}</p>}
      <p className="text-xs text-muted-foreground">{t("cameraNote")}</p>
    </div>
  );
}
