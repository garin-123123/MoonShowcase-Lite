# 月展 Lite

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md)

用 Blender 把整套模型排成一張展示圖。月展在新場景中排列副本，原場景的物件會留在原位。

**[下載安裝包 · Beta 7](download/MoonShowcase-Lite-v0.10.0-beta.7.zip?raw=true)** · [觀看兩分鐘示範](https://www.youtube.com/watch?v=EmLEuB2Qw_4) · [檔案校驗值](download/SHA256SUMS.txt)

[![左側是漢堡的分層零件，右側是排好的九件食物。](docs/images/demo.jpg)](https://www.youtube.com/watch?v=EmLEuB2Qw_4)

示範中的雙層漢堡由十個網格組成。做菜單時，把每件商品的零件放在各自的集合中，選「自動分組」。想看零件時，選「逐一網格」。同一份檔案就能分別展示 9 件食物和 40 個零件。

## 做出第一張圖

1. 保留下載的 ZIP，無須解壓縮。在 Blender 的 **Edit → Preferences → Add-ons** 右上選單選 **Install from Disk**，選取 ZIP 並啟用外掛。請使用上方安裝包，別選 GitHub 的原始碼壓縮檔。
2. 在物件模式下將游標移到 3D 視窗，按 **N** 展開側欄，找到「月展 Lite」。地球圖示可切換語言。
3. 讓要展示的網格可見。啟用「只排選取項」時，自動分組會依集合與父子關係帶入同組零件。
4. 將游標停在「網格」「律動」「圓環」上預覽，再按「一鍵排版」。檢查數量，調整間距、統一尺寸或編號換位。
5. 選擇冰藍、白色或透明背景，按「預覽光影」檢查效果，再按「匯出 PNG」選擇新檔名。

「回到原場景」會保留展示場景。副本可能與原物件共用材質和紋理。若要保留新場景，關閉前請儲存檔案。

100% 解析度下，橫圖為 1500 × 1000，方圖為 1200 × 1200，直圖為 1000 × 1250。每次匯出一張，最多排列 500 件。已在 Windows 的 Blender 5.3.1 以 Cycles 驗證。安裝清單最低版本為 4.5，其他版本與系統仍待驗證。示範模型不包含在安裝包中。

[圖文指南（英文）](docs/quick-start.md) · [回報問題](CONTRIBUTING.md) · [授權](LICENSE) · [素材來源](docs/credits.md)
