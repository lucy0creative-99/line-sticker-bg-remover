import os
import zipfile
from collections import deque
from PIL import Image, ImageFilter

INPUT_DIR = "."
OUTPUT_DIR = "output"
ZIP_FILE = "../cafe_stickers.zip"
CANVAS_SIZE = (370, 320)
STROKE_WIDTH = 12
GAP_SEAL_RADIUS = 15

os.makedirs(OUTPUT_DIR, exist_ok=True)

files = [f"{i:02d}.png" for i in range(1, 17)]

def color_dist(c1, c2):
    return max(abs(c1[0]-c2[0]), abs(c1[1]-c2[1]), abs(c1[2]-c2[2]))

def process_sticker(filename):
    in_path = os.path.join(INPUT_DIR, filename)
    out_path = os.path.join(OUTPUT_DIR, filename)
    
    if not os.path.exists(in_path):
        print(f"Skipping {filename}, not found.")
        return False
        
    print(f"Processing {filename}...")
    img = Image.open(in_path).convert("RGBA")
    width, height = img.size
    
    # 1. Thicken foreground to seal gaps
    thick_img = img.filter(ImageFilter.MinFilter(GAP_SEAL_RADIUS))
    pixels_thick = thick_img.load()
    
    # 2. Floodfill on the thickened image
    visited = set()
    q = deque()
    corners = [(0,0), (width-1, 0), (0, height-1), (width-1, height-1)]
    for c in corners:
        q.append(c)
        visited.add(c)
        
    bg_color = pixels_thick[0,0]
    tolerance = 20
    
    bg_mask = Image.new("L", (width, height), 0)
    bg_mask_pixels = bg_mask.load()
    
    while q:
        x, y = q.popleft()
        if color_dist(pixels_thick[x,y], bg_color) <= tolerance:
            bg_mask_pixels[x,y] = 255
            for dx, dy in [(0,1), (1,0), (0,-1), (-1,0)]:
                nx, ny = x+dx, y+dy
                if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    q.append((nx, ny))
                    
    # 3. Dilate the background mask to restore original edges
    bg_mask = bg_mask.filter(ImageFilter.MaxFilter(GAP_SEAL_RADIUS))
    
    # 4. Apply mask to original image
    bg_mask_pixels_final = bg_mask.load()
    pixels = img.load()
    for y in range(height):
        for x in range(width):
            if bg_mask_pixels_final[x,y] == 255:
                pixels[x,y] = (255, 255, 255, 0)
                
    # 5. Trim transparent borders
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
        
    # 6. Add stroke
    mask = img.split()[-1]
    
    stroke_bg = Image.new("L", (img.width + STROKE_WIDTH*2, img.height + STROKE_WIDTH*2), 0)
    stroke_bg.paste(mask, (STROKE_WIDTH, STROKE_WIDTH))
    stroke_bg = stroke_bg.filter(ImageFilter.MaxFilter(size=STROKE_WIDTH*2+1))
    
    stroke_bg = stroke_bg.filter(ImageFilter.GaussianBlur(radius=1.5))
    stroke_bg = stroke_bg.point(lambda p: 255 if p > 128 else 0)
    
    stroke_img = Image.new("RGBA", stroke_bg.size, (255, 255, 255, 255))
    stroke_img.putalpha(stroke_bg)
    
    stroke_img.paste(img, (STROKE_WIDTH, STROKE_WIDTH), img)
    
    # 7. Resize to fit within 370x320
    stroke_img.thumbnail(CANVAS_SIZE, Image.Resampling.LANCZOS)
    
    # 8. Place on transparent canvas centered
    canvas = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    char_x = (CANVAS_SIZE[0] - stroke_img.width) // 2
    char_y = (CANVAS_SIZE[1] - stroke_img.height) // 2
    canvas.paste(stroke_img, (char_x, char_y), stroke_img)
    
    canvas.save(out_path, "PNG")
    return True

for f in files:
    process_sticker(f)

print("Creating main and tab icons...")
first_sticker_path = os.path.join(OUTPUT_DIR, "01.png")
if os.path.exists(first_sticker_path):
    first_sticker = Image.open(first_sticker_path).convert("RGBA")
    
    bbox = first_sticker.getbbox()
    if bbox:
        trimmed = first_sticker.crop(bbox)
    else:
        trimmed = first_sticker
        
    main_canvas = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    trimmed_main = trimmed.copy()
    trimmed_main.thumbnail((240, 240), Image.Resampling.LANCZOS)
    mx = (240 - trimmed_main.width) // 2
    my = (240 - trimmed_main.height) // 2
    main_canvas.paste(trimmed_main, (mx, my), trimmed_main)
    main_canvas.save(os.path.join(OUTPUT_DIR, "main.png"), "PNG")
    
    tab_canvas = Image.new("RGBA", (96, 74), (0, 0, 0, 0))
    trimmed_tab = trimmed.copy()
    trimmed_tab.thumbnail((96, 74), Image.Resampling.LANCZOS)
    tx = (96 - trimmed_tab.width) // 2
    ty = (74 - trimmed_tab.height) // 2
    tab_canvas.paste(trimmed_tab, (tx, ty), trimmed_tab)
    tab_canvas.save(os.path.join(OUTPUT_DIR, "tab.png"), "PNG")

print("Zipping package...")
with zipfile.ZipFile(ZIP_FILE, 'w', zipfile.ZIP_DEFLATED) as zf:
    for item in os.listdir(OUTPUT_DIR):
        if item.endswith(".png"):
            zf.write(os.path.join(OUTPUT_DIR, item), item)

print(f"Done! Zip file saved at {ZIP_FILE}")
