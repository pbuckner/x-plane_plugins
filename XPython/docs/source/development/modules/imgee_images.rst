ImGee Images
============

.. py:currentmodule:: imgee

To use::

  import imgee

Register and draw Your own images in Markdown, badges and pills, or by themselves. (For ImGee's built-in icons, see :doc:`imgee_icons`.)

Images are registered by name, from the bytes of an image file (PNG, JPEG, BMP, GIF or TGA), and can then be used by name in:

.. rst-class:: compact
               
* Markdown as ``![alt](name)`` and ``<img src="name">``,
* :doc:`badges and pills <imgee_badges>` as the *icon* parameter, and 
* :func:`image` directly.

.. note:: Markdown and styled text read no image files or web addresses: register the images you use. Only
          :func:`document_viewer` has the ability to load image files from disk and from the web.

Registration can and should occur outside of the draw callback::

  with open(os.path.join(myDir, "logo.png"), "rb") as fp:
      ok, w, h = imgee.register_memory_image("logo", fp.read())
  ...
  imgee.markdown.text("![Our logo](logo)\n\nWelcome!")

The bytes need not come from a file. An image you draw -- for example with Pillow, which XPPython3 installs -- works
the same way, saved as PNG into memory. A pentagon::

  import io
  import math
  from PIL import Image, ImageDraw

  size = 64
  img = Image.new("RGBA", (size, size), (0, 0, 0, 0))                     # transparent background
  c, r = size / 2, size / 2 - 2
  points = [(c + r * math.sin(2 * math.pi * k / 5), c - r * math.cos(2 * math.pi * k / 5)) for k in range(5)]
  ImageDraw.Draw(img).polygon(points, fill=(255, 160, 0, 255))
  buf = io.BytesIO()
  img.save(buf, format="PNG")
  ok, w, h = imgee.register_memory_image("pentagon", buf.getvalue())      # (True, 64, 64)
  ...
  imgee.markdown.text("A pentagon: ![pentagon](pentagon)")

.. py:function:: register_memory_image(name, data) -> (bool, int, int)

   :param str name: The image's name
   :param bytes data: The contents of an image file
   :return: (ok, width, height): ok is False if *data* could not be decoded

   Images are shared by all windows.

.. py:function:: unregister_memory_image(name) -> None

   :param str name: The image's name

   Forget the named image.

.. py:function:: has_memory_image(name) -> bool

   :return: True if an image is registered with that name.

.. py:function:: memory_image_names() -> list[str]

   :return: The names of the registered images, sorted.

.. py:function:: image(name, size=None) -> bool

   :param str name: The image's name
   :param imgui.ImVec2 | None size: Size to draw (None: the image's own)
   :return: False if there is no such image

   Draw a registered image, as ``imgui.image()`` does.
