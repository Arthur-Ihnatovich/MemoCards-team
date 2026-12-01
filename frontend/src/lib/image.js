// Подготовка аватарки в браузере: обрезать до квадрата по центру и уменьшить до size×size.
// Так на сервер уходит маленький файл (обычно 10–30 КБ), а все аватарки одинаковые по форме.
// Рисуем через <canvas>: это стандартный инструмент браузера для работы с картинками.

/** Прочитать файл как картинку <img>. */
function loadImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      URL.revokeObjectURL(url);
      resolve(image);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('not an image'));
    };
    image.src = url;
  });
}

/** Квадрат size×size из середины картинки. Возвращает Blob (WebP, а если браузер не умеет — PNG). */
export async function squareImage(file, size = 256) {
  const image = await loadImage(file);
  const side = Math.min(image.naturalWidth, image.naturalHeight);
  const sx = (image.naturalWidth - side) / 2;
  const sy = (image.naturalHeight - side) / 2;

  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const context = canvas.getContext('2d');
  context.imageSmoothingQuality = 'high';
  context.drawImage(image, sx, sy, side, side, 0, 0, size, size);

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/webp', 0.9));
  if (blob && blob.type === 'image/webp') return blob;
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
}
