NASA真实地表 8K 北美俯瞰图制作包

1. 解压本ZIP（确保两个文件在同一文件夹）。
2. 电脑需要可访问 NASA 网站的互联网连接，以及 Python 3.10+。
3. 安装依赖：pip install requests numpy pillow opencv-python
4. 运行：python build_nasa_earth.py
5. 程序自动下载NASA影像，并生成 North_America_NASA_composite_8K.png （7680×4608）。

NASA原始数据：
蓝色弹珠 Blue Marble Next Generation with Topography (2004年7月月度合成)：
https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/
城市灯光 Black Marble (2016年年度合成)：
https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/

重要说明：地表和城市灯光由NASA观测合成图纹理绘制到球体上。原图的卫星、太阳光、扫描锥和太空背景是艺术绘制，不是NASA观测。时间是视觉示意，夜间灯光与月度地表不是同一天同一时刻。夜间灯光在白天掩膜区被抑制。

建议计算机内存至少 8 GB（推荐 16 GB），输出文件和数据缓存可能占用数百MB。
