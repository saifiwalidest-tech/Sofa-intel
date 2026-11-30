"use client";

import React, { useEffect, useState } from "react";
import { Factory, CheckCircle2, MapPin, PhoneCall } from "lucide-react";
import { apiFetch, Seller, extractCallablePhones, buildGoogleMapsUrl } from "@/lib/api";

export default function ManufacturersPage() {
  const [sellers, setSellers] = useState<Seller[]>([]);

  useEffect(() => {
    apiFetch<{ items: Seller[] }>("/api/v1/manufacturers")
      .then((d) => setSellers(d.items))
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">دليل المصانع والحرفيين في الجزائر (58 ولاية)</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {sellers.map((s) => {
          const phones = extractCallablePhones(s.public_contact);
          const mapsUrl = buildGoogleMapsUrl(`${s.name} ${s.business_address || s.commune} ${s.wilaya_name} Algeria`);
          return (
            <div key={s.id} className="rounded-2xl border border-wood-500/25 bg-white dark:bg-navy-900 p-5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="font-bold flex items-center gap-2">
                  <Factory className="w-4 h-4 text-emerald-500" />
                  {s.name}
                </div>
                <a
                  href={mapsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-bold text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/25"
                >
                  <MapPin className="w-3.5 h-3.5" />
                  خرائط Google
                </a>
              </div>
              <div className="text-xs opacity-80">{s.wilaya_name} — {s.commune} | {s.business_address || "العنوان غير محدد"}</div>
              {phones.length > 0 && (
                <div className="flex flex-wrap gap-2 text-xs">
                  {phones.map((ph) => (
                    <a
                      key={ph.tel}
                      href={ph.tel}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/15 px-2.5 py-1 font-bold text-emerald-700 dark:text-emerald-400"
                    >
                      <PhoneCall className="w-3.5 h-3.5" />
                      {ph.display}
                    </a>
                  ))}
                </div>
              )}
              <div className="flex flex-wrap gap-2 text-[11px] pt-1">
                {s.custom_orders_supported && <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="w-3 h-3" /> تفصيل حسب الطلب</span>}
                {s.has_written_warranty && <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="w-3 h-3" /> ضمان مكتوب</span>}
                {s.cash_on_delivery && <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="w-3 h-3" /> الدفع عند الاستلام</span>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
