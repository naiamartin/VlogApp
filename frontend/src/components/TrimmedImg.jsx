import { useEffect, useState } from "react";

// Avatars uploaded before the backend started cropping them still have a big
// transparent margin, so the person looks small. This crops that margin in the
// browser (once per picture) so everybody is shown at the same size.
const cache = new Map(); // url -> trimmed data URL (or the original url)

function trim(url) {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous"; // needed to read pixels (Supabase allows it)
    img.onload = () => {
      try {
        const { naturalWidth: w, naturalHeight: h } = img;
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0);
        const { data } = ctx.getImageData(0, 0, w, h);

        let minX = w, minY = h, maxX = -1, maxY = -1;
        for (let y = 0; y < h; y++) {
          for (let x = 0; x < w; x++) {
            if (data[(y * w + x) * 4 + 3] > 24) {
              if (x < minX) minX = x;
              if (x > maxX) maxX = x;
              if (y < minY) minY = y;
              if (y > maxY) maxY = y;
            }
          }
        }

        const cw = maxX - minX + 1;
        const ch = maxY - minY + 1;
        // nothing visible, or nothing to crop (already tight / opaque photo)
        if (maxX < 0 || (cw >= w * 0.97 && ch >= h * 0.97)) return resolve(url);

        const out = document.createElement("canvas");
        out.width = cw;
        out.height = ch;
        out.getContext("2d").drawImage(canvas, minX, minY, cw, ch, 0, 0, cw, ch);
        resolve(out.toDataURL("image/png"));
      } catch {
        resolve(url); // e.g. the browser blocked reading the pixels
      }
    };
    img.onerror = () => resolve(url);
    img.src = url;
  });
}

// Same props as <img>. Renders nothing until the crop is ready (no flicker).
export default function TrimmedImg({ src, onError, style, ...rest }) {
  const [shown, setShown] = useState(() => cache.get(src) || null);

  useEffect(() => {
    let active = true;
    if (cache.has(src)) {
      setShown(cache.get(src));
    } else {
      setShown(null);
      trim(src).then((result) => {
        cache.set(src, result);
        if (active) setShown(result);
      });
    }
    return () => {
      active = false;
    };
  }, [src]);

  return (
    <img
      {...rest}
      src={shown || undefined}
      onError={onError}
      style={{ ...style, visibility: shown ? "visible" : "hidden" }}
    />
  );
}
