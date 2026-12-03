"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { customersApi, documentsApi, photosApi } from "@/services/api";

export default function CustomerProfilePage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const t = useTranslations("customers");
  const common = useTranslations("common");
  const tKyc = useTranslations("kyc");
  const queryClient = useQueryClient();

  const customer = useQuery({ queryKey: ["customer", id], queryFn: () => customersApi.get(id) });
  const summary = useQuery({
    queryKey: ["customer-summary", id],
    queryFn: () => customersApi.summary(id),
  });
  const documents = useQuery({
    queryKey: ["documents", id],
    queryFn: () => documentsApi.list(id),
  });
  const photos = useQuery({ queryKey: ["photos", id], queryFn: () => photosApi.list(id) });

  const archive = useMutation({
    mutationFn: () => customersApi.archive(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["customer", id] }),
  });

  if (customer.isPending) return <p className="text-sm">{common("loading")}</p>;
  if (customer.isError || !customer.data)
    return <p className="text-sm text-destructive">{common("error")}</p>;

  const c = customer.data;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{c.full_name}</h1>
          <p className="font-mono text-sm text-muted-foreground">{c.customer_id}</p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link href={`/kyc/${c.id}`}>{t("profile.openKyc")}</Link>
          </Button>
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="destructive" disabled={c.status === "archived"}>
                {t("archive")}
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{t("archive")}</DialogTitle>
              </DialogHeader>
              <p className="text-sm text-muted-foreground">{t("archiveConfirm")}</p>
              <Button
                variant="destructive"
                className="mt-4"
                disabled={archive.isPending}
                onClick={() => archive.mutate()}
              >
                {t("archive")}
              </Button>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>{t("profile.title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Detail label={t("form.phone")} value={c.phone} />
            <Detail label={t("form.city")} value={`${c.city}, ${c.state} - ${c.pin_code}`} />
            <Detail label={t("form.address")} value={c.address} />
            <Detail label={t("profile.kycStatus")}
              value={tKyc(`status.${summary.data?.kyc_status ?? "not_started"}`)} />
            <Detail label={t("table.status")} value={c.status} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("profile.documents")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {documents.isSuccess && documents.data.length === 0 && (
              <p className="text-sm text-muted-foreground">{t("profile.noDocuments")}</p>
            )}
            {documents.data?.map((doc) => (
              <div key={doc.id} className="flex items-center justify-between gap-3 border-b py-2 text-sm last:border-0">
                <span>{doc.document_type}</span>
                <span className="text-muted-foreground">{doc.document_number_masked ?? "—"}</span>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={documentsApi.contentUrl(c.id, doc.id, "front")}
                  alt={doc.document_type}
                  className="h-12 w-16 rounded border object-cover"
                />
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("profile.photos")}</CardTitle>
          </CardHeader>
          <CardContent>
            {photos.isSuccess && photos.data.length === 0 && (
              <p className="text-sm text-muted-foreground">{t("profile.noPhotos")}</p>
            )}
            <div className="flex flex-wrap gap-3">
              {photos.data?.map((photo) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  key={photo.id}
                  src={photosApi.contentUrl(c.id, photo.id)}
                  alt="Customer photograph"
                  className="h-24 w-20 rounded border object-cover"
                />
              ))}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("profile.loans")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Detail label={t("profile.activeLoans")} value={String(summary.data?.active_loan_count ?? 0)} />
            <Detail label={t("profile.outstanding")} value={summary.data?.outstanding_amount ?? "0.00"} />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  );
}
