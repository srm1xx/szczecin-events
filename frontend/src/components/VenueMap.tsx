import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useMemo, useRef } from "react";
import { useTranslation } from "react-i18next";

import type { VenuePin } from "../api/client";
import { googleDirectionsUrl, googleMapsUrl } from "../lib/format";

const SZCZECIN: L.LatLngTuple = [53.4285, 14.5528];
// the standard OpenStreetMap tiles (tile usage policy: attribution, an identifying referer, light use);
// the dark theme inverts them in CSS rather than loading a second, keyed tile set
const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

type Group = { key: string; lat: number; lng: number; pins: VenuePin[]; count: number };

/** Venues sharing one building (a gallery inside a culture house) become one marker. */
function groupPins(pins: VenuePin[]): Group[] {
  const groups = new Map<string, Group>();
  for (const pin of pins) {
    const { lat, lng } = pin.venue;
    if (lat == null || lng == null) continue;
    const key = `${lat.toFixed(5)},${lng.toFixed(5)}`;
    const group = groups.get(key) ?? { key, lat, lng, pins: [], count: 0 };
    group.pins.push(pin);
    group.count += pin.count;
    groups.set(key, group);
  }
  return [...groups.values()];
}

type Props = {
  pins: VenuePin[];
  selectedId?: string | null;
  hotId?: string | null;
  onSelect?: (venueId: string) => void;
  showCounts?: boolean;
  label: string;
};

export function VenueMap({ pins, selectedId, hotId, onSelect, showCounts = true, label }: Props) {
  const { t, i18n } = useTranslation();
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const tiles = useRef<L.TileLayer | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);
  const markers = useRef(new Map<string, { marker: L.Marker; venueIds: string[] }>());
  const fit = useRef<() => void>(() => {});
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  const groups = useMemo(() => groupPins(pins), [pins]);
  const shape = groups.map((g) => g.key).join("|");

  useEffect(() => {
    if (!element.current) return;
    const instance = L.map(element.current, { scrollWheelZoom: false, zoomControl: true }).setView(SZCZECIN, 14);
    layer.current = L.layerGroup().addTo(instance);
    map.current = instance;
    // the map may first render hidden (the phone's list view) and needs its size again when shown
    let wasHidden = element.current.clientWidth === 0;
    const resize = new ResizeObserver(([entry]) => {
      instance.invalidateSize();
      if (wasHidden && entry.contentRect.width > 0) fit.current();
      wasHidden = entry.contentRect.width === 0;
    });
    resize.observe(element.current);
    return () => {
      resize.disconnect();
      instance.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    if (!map.current) return;
    tiles.current?.remove();
    tiles.current = L.tileLayer(TILES, { attribution: ATTRIBUTION, maxZoom: 19 }).addTo(map.current);
  }, []);

  useEffect(() => {
    if (!map.current || !layer.current) return;
    layer.current.clearLayers();
    markers.current.clear();

    for (const group of groups) {
      const popup = document.createElement("div");
      popup.className = "popup";
      for (const pin of group.pins) {
        const name = document.createElement("strong");
        name.textContent = pin.venue.name;
        popup.append(name);
        if (pin.venue.address) {
          const address = document.createElement("span");
          address.className = "muted";
          address.textContent = pin.venue.address;
          popup.append(address);
        }
        if (showCounts) {
          const count = document.createElement("span");
          count.textContent = t("map.events", { count: pin.count });
          popup.append(count);
        }
        if (onSelectRef.current) {
          const show = document.createElement("button");
          show.type = "button";
          show.textContent = t("map.show");
          show.addEventListener("click", () => {
            onSelectRef.current?.(pin.venue.id);
            map.current?.closePopup();
          });
          const actions = document.createElement("div");
          actions.className = "popup-actions";
          actions.append(show);
          popup.append(actions);
        }
      }
      const links = document.createElement("div");
      links.className = "popup-actions";
      for (const [text, href] of [
        [t("map.googleMaps"), googleMapsUrl(group.lat, group.lng)],
        [t("map.directions"), googleDirectionsUrl(group.lat, group.lng)],
      ]) {
        const link = document.createElement("a");
        link.href = href;
        link.target = "_blank";
        link.rel = "noreferrer";
        link.textContent = text;
        links.append(link);
      }
      popup.append(links);

      const marker = L.marker([group.lat, group.lng], {
        title: group.pins.map((p) => p.venue.name).join(", "),
        icon: L.divIcon({
          className: "",
          html: `<span class="pin">${showCounts ? group.count : ""}</span>`,
          iconSize: [34, 34],
          iconAnchor: [17, 17],
          popupAnchor: [0, -18],
        }),
      }).bindPopup(popup);
      marker.addTo(layer.current);
      markers.current.set(group.key, { marker, venueIds: group.pins.map((p) => p.venue.id) });
    }
  }, [groups, i18n.language, showCounts]);

  fit.current = () => {
    if (!map.current || groups.length === 0) return;
    if (groups.length === 1) {
      map.current.setView([groups[0].lat, groups[0].lng], 16);
    } else {
      map.current.fitBounds(L.latLngBounds(groups.map((g) => [g.lat, g.lng] as L.LatLngTuple)), {
        padding: [48, 48],
        maxZoom: 16,
      });
    }
  };
  useEffect(() => {
    fit.current();
  }, [shape]);

  useEffect(() => {
    for (const { marker, venueIds } of markers.current.values()) {
      const pin = marker.getElement()?.querySelector(".pin");
      pin?.classList.toggle("is-hot", Boolean(hotId && venueIds.includes(hotId)));
      pin?.classList.toggle("is-selected", Boolean(selectedId && venueIds.includes(selectedId)));
      marker.setZIndexOffset(hotId && venueIds.includes(hotId) ? 1000 : 0);
    }
  }, [hotId, selectedId, groups]);

  return <div ref={element} className="map" role="region" aria-label={label} />;
}
