import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef } from "react";
import { DEFAULT_CENTER, TILE_ATTRIBUTION, TILE_URL } from "@/components/map/LeafletMap";

export function AreaMapPicker({ points, onPoint }: { points: Array<[number, number]>; onPoint: (point: [number, number]) => void }) {
  const element = useRef<HTMLDivElement>(null); const map = useRef<L.Map | null>(null); const overlay = useRef<L.LayerGroup | null>(null); const callback = useRef(onPoint); callback.current = onPoint;
  useEffect(() => {
    if (!element.current) return;
    const instance = L.map(element.current).setView(DEFAULT_CENTER, 14);
    L.tileLayer(TILE_URL, { attribution: TILE_ATTRIBUTION, maxZoom: 19 }).addTo(instance);
    instance.on("click", e => callback.current([e.latlng.lat, e.latlng.lng]));
    map.current = instance; overlay.current = L.layerGroup().addTo(instance);
    return () => { instance.remove(); map.current = null; overlay.current = null; };
  }, []);
  useEffect(() => {
    const layer = overlay.current; if (!layer) return; layer.clearLayers();
    points.forEach(p => L.circleMarker(p, { radius: 5, color: "#285b43", fillOpacity: 1 }).addTo(layer));
    if (points.length >= 3) L.polygon(points, { color: "#285b43", fillColor: "#66896d", fillOpacity: 0.2 }).addTo(layer);
    if (points.length) map.current?.panTo(points[points.length - 1], { animate: false });
  }, [points]);
  return <div ref={element} role="application" aria-label="Draw report area by clicking polygon vertices on the map" className="h-72 w-full rounded-lg border border-line" />;
}
