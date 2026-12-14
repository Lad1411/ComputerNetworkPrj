# Slide bảo vệ TLS — HUST Beamer

Upstream: [HUST-Beamer-Theme](https://github.com/k1m1nonawa4869/HUST-Beamer-Theme),
nhánh `vanetta-fork`, commit `2e9214dda936c5e4922df190dc3f1088a9f3cb5d`.
Vendored sáu file `source/*.sty` và ba PNG cần dùng trong `assets/`.

Chỉnh sửa theme duy nhất: bỏ dependency `colortbl` trong `hust-core.sty` vì
bộ MiKTeX hiện có thiếu gói này, còn deck không dùng bảng tô màu ô.
Font được chọn bằng `font=arial,titlefont=same`; không sửa font của theme.

Từ `docs/slides/beamer`, chạy trong Git Bash:

```bash
xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense.tex
xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense.tex
mv TLS_Defense.pdf ../TLS_Defense.pdf
```

LuaLaTeX cũng dùng được khi có đủ gói: thay `xelatex` bằng `lualatex`.
Không cần Biber hay shell escape. Lời thoại nằm trong
[Defense_Guide.md](../../Defense_Guide.md).
