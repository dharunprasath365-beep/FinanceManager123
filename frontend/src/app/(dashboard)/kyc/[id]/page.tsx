"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { CameraCapture } from "@/components/kyc/camera-capture";
import { KycStatusBadge } from "@/components/kyc/kyc-status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, customersApi, documentsApi, kycApi, photosApi } from "@/services/api";

type Decision = "approve" | "reject" | "request_information" | "request_new_photo" | "request_corrected_document";

export default function KycWorkflowPage() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations("kyc");
  const common = useTranslations("common");
  const queryClient = useQueryClient();

  const customer = useQuery({ queryKey: ["customer", id], queryFn: () => customersApi.get(id) });
  const documents = useQuery({ queryKey: ["documents", id], queryFn: () => documentsApi.list(id) });
  const photos = useQuery({ queryKey: ["photos", id], queryFn: () => photosApi.list(id) });
  const kyc = useQuery({ queryKey: ["kyc", id], queryFn: () => kycApi.current(id) });
  const attempts = useQuery({ queryKey: ["kyc-attempts", id], queryFn: () => kycApi.attempts(id) });
  const consents = useQuery({ queryKey: ["kyc-consents", id], queryFn: () => kycApi.consents(id) });

  const [photoConsentChecked, setPhotoConsentChecked] = useState(false);
  const [faceConsentChecked, setFaceConsentChecked] = useState(false);
  const [docType, setDocType] = useState("aadhaar");
  const [last4, setLast4] = useState("");
  const [front, setFront] = useState<File | null>(null);
  const [back, setBack] = useState<File | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<string | null>(null);
  const [selectedPhoto, setSelectedPhoto] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  useEffect(() => {
    if (kyc.data?.document_id) setSelectedDoc(kyc.data.document_id);
    if (kyc.data?.photo_id) setSelectedPhoto(kyc.data.photo_id);
  }, [kyc.data]);

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["kyc", id] });
    void queryClient.invalidateQueries({ queryKey: ["kyc-attempts", id] });
    void queryClient.invalidateQueries({ queryKey: ["kyc-consents", id] });
    void queryClient.invalidateQueries({ queryKey: ["documents", id] });
    void queryClient.invalidateQueries({ queryKey: ["photos", id] });
    void queryClient.invalidateQueries({ queryKey: ["customers"] });
  };

  const consentPhoto = useMutation({
    mutationFn: () => kycApi.consent(id, "photo_capture", true),
    onSuccess: invalidateAll,
  });
  const consentFace = useMutation({
    mutationFn: () => kycApi.consent(id, "face_comparison", true),
    onSuccess: invalidateAll,
  });
  const uploadDoc = useMutation({
    mutationFn: () =>
      documentsApi.upload(id, {
        document_type: docType,
        document_number_last4: last4 || undefined,
        front: front!,
        back,
      }),
    onSuccess: (doc) => {
      setSelectedDoc(doc.id);
      invalidateAll();
    },
  });
  const uploadPhoto = useMutation({
    mutationFn: ({ file, capturedAt }: { file: File; capturedAt: string }) =>
      photosApi.upload(id, { file, capturedAt }),
    onSuccess: (photo) => {
      setSelectedPhoto(photo.id);
      invalidateAll();
    },
  });
  const submit = useMutation({
    mutationFn: () => kycApi.submit(id, selectedDoc!, selectedPhoto!),
    onSuccess: invalidateAll,
  });
  const match = useMutation({
    mutationFn: () => kycApi.match(kyc.data!.id),
    onSuccess: invalidateAll,
  });
  const decide = useMutation({
    mutationFn: (decision: Decision) => kycApi.decide(kyc.data!.id, decision, reason || undefined),
    onSuccess: invalidateAll,
  });

  const photoConsentRecorded = consents.data?.some(
    (c) => c.consent_type === "photo_capture" && !c.withdrawn_at,
  );
  const faceConsentRecorded = consents.data?.some(
    (c) => c.consent_type === "face_comparison" && !c.withdrawn_at,
  );
  const workflowErrors = [
    consentPhoto.error,
    consentFace.error,
    uploadDoc.error,
    uploadPhoto.error,
    submit.error,
    match.error,
    decide.error,
  ].filter((error): error is Error => error !== null);

  const decisions: Array<[Decision, string]> = [
    ["approve", t("approve")],
    ["reject", t("reject")],
    ["request_information", t("requestInfo")],
    ["request_new_photo", t("requestNewPhoto")],
    ["request_corrected_document", t("requestDocument")],
  ];

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-tight">
        {t("workflow", { name: customer.data?.full_name ?? "" })}
      </h1>
      {workflowErrors.length > 0 && (
        <div role="alert" className="space-y-1 rounded-md border border-destructive/40 p-3 text-sm text-destructive">
          {workflowErrors.map((error, index) => (
            <p key={index}>{error instanceof ApiError ? error.message : common("error")}</p>
          ))}
        </div>
      )}
      {kyc.data && (
        <div className="flex items-center gap-3">
          <KycStatusBadge status={kyc.data.status} />
          <p className="text-sm text-muted-foreground">
            {t("attempts")}: {kyc.data.attempt_number}
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>{t("consentPhoto")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={photoConsentChecked}
                onChange={(e) => setPhotoConsentChecked(e.target.checked)}
                disabled={photoConsentRecorded}
                className="mt-1"
              />
              <span>{t("consentPhoto")}</span>
            </label>
            <Button
              size="sm"
              variant="outline"
              disabled={!photoConsentChecked || Boolean(photoConsentRecorded) || consentPhoto.isPending}
              onClick={() => consentPhoto.mutate()}
            >
              {t("recordConsent")}
            </Button>
            {photoConsentRecorded && <p className="text-xs text-primary">{t("consentSaved")}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("consentFace")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={faceConsentChecked}
                onChange={(e) => setFaceConsentChecked(e.target.checked)}
                disabled={faceConsentRecorded}
                className="mt-1"
              />
              <span>{t("consentFace")}</span>
            </label>
            <Button
              size="sm"
              variant="outline"
              disabled={!faceConsentChecked || Boolean(faceConsentRecorded) || consentFace.isPending}
              onClick={() => consentFace.mutate()}
            >
              {t("recordConsent")}
            </Button>
            {faceConsentRecorded && <p className="text-xs text-primary">{t("consentSaved")}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("documentSection")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            >
              {["aadhaar", "driving_licence", "voter_id", "passport", "other"].map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
            <input
              value={last4}
              onChange={(e) => setLast4(e.target.value)}
              placeholder={t("last4")}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            />
            <label className="block text-xs text-muted-foreground">
              {t("front")}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,application/pdf"
                onChange={(e) => setFront(e.target.files?.[0] ?? null)}
                className="mt-1 block w-full text-sm"
              />
            </label>
            <label className="block text-xs text-muted-foreground">
              {t("back")}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,application/pdf"
                onChange={(e) => setBack(e.target.files?.[0] ?? null)}
                className="mt-1 block w-full text-sm"
              />
            </label>
            <Button
              size="sm"
              disabled={!front || uploadDoc.isPending}
              onClick={() => uploadDoc.mutate()}
            >
              {t("uploadDocument")}
            </Button>
            {documents.data?.map((doc) => (
              <label key={doc.id} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name="doc"
                  checked={selectedDoc === doc.id}
                  onChange={() => setSelectedDoc(doc.id)}
                />
                {doc.document_type} · {doc.document_number_masked ?? "—"}
              </label>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("photoSection")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <CameraCapture
              disabled={!photoConsentRecorded}
              onCapture={(file, capturedAt) => uploadPhoto.mutate({ file, capturedAt })}
            />
            {photos.data?.map((photo) => (
              <label key={photo.id} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name="photo"
                  checked={selectedPhoto === photo.id}
                  onChange={() => setSelectedPhoto(photo.id)}
                />
                {new Date(photo.captured_at).toLocaleString()}
              </label>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button
          disabled={!selectedDoc || !selectedPhoto || submit.isPending}
          onClick={() => submit.mutate()}
        >
          {t("submit")}
        </Button>
        {kyc.data && (
          <Button
            variant="outline"
            disabled={!faceConsentRecorded || match.isPending}
            onClick={() => match.mutate()}
          >
            {t("match")}
          </Button>
        )}
        {kyc.data && !faceConsentRecorded && (
          <p className="self-center text-sm text-muted-foreground">{t("faceConsentRequired")}</p>
        )}
      </div>

      {kyc.data && (
        <Card>
          <CardHeader>
            <CardTitle>{t("matchResult")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p>{kyc.data.face_match_status.replaceAll("_", " ")}</p>
            <p className="text-muted-foreground">
              {kyc.data.face_match_score === null
                ? t("noScore")
                : `${t("rawCosineScore")}: ${Number(kyc.data.face_match_score).toFixed(4)}`}
            </p>
            <p className="text-muted-foreground">{t("scoreNotice")}</p>
            {kyc.data.face_match_details?.message && (
              <p className="text-muted-foreground">{kyc.data.face_match_details.message}</p>
            )}
          </CardContent>
        </Card>
      )}

      {kyc.data?.status === "manual_review_required" && (
        <Card>
          <CardHeader>
            <CardTitle>{t("review")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              {selectedDoc && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={documentsApi.contentUrl(id, selectedDoc, "front")}
                  alt="Identity document"
                  className="max-h-64 w-full rounded border object-contain"
                />
              )}
              {selectedPhoto && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={photosApi.contentUrl(id, selectedPhoto)}
                  alt="Live photograph"
                  className="max-h-64 w-full rounded border object-contain"
                />
              )}
            </div>
            <input
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("reason")}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            />
            <div className="flex flex-wrap gap-2">
              {decisions.map(([decision, label]) => (
                <Dialog key={decision}>
                  <DialogTrigger asChild>
                    <Button
                      variant={decision === "approve" ? "default" : "outline"}
                      size="sm"
                    >
                      {label}
                    </Button>
                  </DialogTrigger>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>{label}</DialogTitle>
                    </DialogHeader>
                    <p className="text-sm text-muted-foreground">{common("confirm")}?</p>
                    <Button
                      className="mt-4"
                      disabled={decide.isPending}
                      onClick={() => decide.mutate(decision)}
                    >
                      {common("confirm")}
                    </Button>
                  </DialogContent>
                </Dialog>
              ))}
            </div>
            {decide.isSuccess && <p className="text-sm text-primary">{t("decisionSaved")}</p>}
            {decide.error && (
              <p className="text-sm text-destructive">
                {decide.error instanceof ApiError ? decide.error.message : common("error")}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {attempts.data && attempts.data.items.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>{t("attempts")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 text-sm">
            {attempts.data.items.map((attempt) => (
              <div key={attempt.id} className="flex justify-between border-b py-2 last:border-0">
                <span>#{attempt.attempt_number}</span>
                <span>{t("status." + attempt.status)}</span>
                <span className="text-muted-foreground">
                  {new Date(attempt.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
