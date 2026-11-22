import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useRef, useState } from "react";

import { ApiError, fetchProtectedBlob } from "@/api/client";
import type { OfflineMapMetadata } from "@/api/types";
import { cn } from "@/lib/cn";

type TileResource = { controller: AbortController; objectUrl?: string };

/** Leaflet grid layer that fetches every local tile with the admin Bearer token. */
class AuthenticatedTileLayer extends L.GridLayer {
  private readonly resources = new Map<HTMLImageElement, TileResource>();
  private readonly onTileUnload = (event: L.TileEvent) => this.release(event.tile as HTMLImageElement);

  constructor(metadata: OfflineMapMetadata, private readonly onTileError: (error: unknown) => void) {
    super({
      tileSize: 256,
      minZoom: metadata.min_zoom,
      maxZoom: metadata.max_zoom,
      maxNativeZoom: metadata.max_zoom,
      noWrap: true,
      updateWhenIdle: true,
      keepBuffer: 1,
      attribution: metadata.attribution.replace(/\u00c2\u00a9|\ufffd/g, "\u00a9"),
    });
    this.on("tileunload", this.onTileUnload);
  }

  createTile(coords: L.Coords, done: L.DoneCallback): HTMLElement {
    const tile = document.createElement("img");
    tile.alt = "";
    tile.setAttribute("role", "presentation");
    const controller = new AbortController();
    const resource: TileResource = { controller };
    this.resources.set(tile, resource);
    const path = `/api/v1/admin/map/offline/${coords.z}/${coords.x}/${coords.y}`;
    fetchProtectedBlob(path, controller.signal).then((blob) => {
      if (controller.signal.aborted) return;
      resource.objectUrl = URL.createObjectURL(blob);
      tile.onload = () => done(undefined, tile);
      tile.onerror = () => done(new Error("Offline map tile could not be decoded."), tile);
      tile.src = resource.objectUrl;
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      this.onTileError(error);
      done(error as Error, tile);
    });
    return tile;
  }

  private release(tile: HTMLImageElement) {
    const resource = this.resources.get(tile);
    if (!resource) return;
    resource.controller.abort();
    if (resource.objectUrl) URL.revokeObjectURL(resource.objectUrl);
    this.resources.delete(tile);
  }

  onRemove(map: L.Map): this {
    for (const tile of this.resources.keys()) this.release(tile);
    return super.onRemove(map);
  }
}

export function AuthenticatedOfflineMap({ metadata, className, onTileError }: {
  metadata: OfflineMapMetadata;
  className?: string;
  onTileError: (error: unknown) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [tileError, setTileError] = useState<unknown>(null);
  const errorRef = useRef(onTileError);
  errorRef.current = onTileError;

  useEffect(() => {
    if (!container.current) return;
    const bounds = L.latLngBounds(
      [metadata.min_latitude, metadata.min_longitude],
      [metadata.max_latitude, metadata.max_longitude],
    );
    const map = L.map(container.current, {
      center: [metadata.center_latitude, metadata.center_longitude],
      zoom: metadata.min_zoom,
      minZoom: metadata.min_zoom,
      maxZoom: metadata.max_zoom,
      maxBounds: bounds,
      maxBoundsViscosity: 1,
      zoomControl: true,
      attributionControl: true,
      scrollWheelZoom: true,
      worldCopyJump: false,
    });
    const layer = new AuthenticatedTileLayer(metadata, (error) => {
      setTileError(error);
      errorRef.current(error);
    }).addTo(map);
    map.attributionControl.setPrefix(false);
    const resize = new ResizeObserver(() => map.invalidateSize({ pan: false }));
    resize.observe(container.current);
    return () => {
      resize.disconnect();
      layer.remove();
      map.remove();
    };
  }, [metadata]);

  return (
    <div className="relative h-full min-h-[360px]">
      <div ref={container} role="region" aria-label="Mobile offline map" className={cn("gt-map isolate h-full w-full bg-sand", className)} />
      {tileError ? (
        <div role="status" className="absolute bottom-8 left-3 z-[500] max-w-sm rounded-lg border border-amber/30 bg-surface/95 px-3 py-2 text-sm text-ink shadow-card">
          {tileError instanceof ApiError && tileError.status === 404
            ? "A requested tile is not present in the mounted offline package."
            : "Offline map tiles could not be loaded from the local server."}
        </div>
      ) : null}
    </div>
  );
}
