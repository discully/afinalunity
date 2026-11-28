from argparse import ArgumentParser
from pathlib import Path
from PIL import Image as PIL_Image
import AFU



class PILImage:

	def __init__(self, img):

		self.transparent = img.blank

		self.image = PIL_Image.new("RGBA", (img.width, img.height) )
		self.pixels = self.image.load()

		for x in range(img.width):
			for y in range(img.height):
				self.set(x, y, img[x][y])


	def get(self, row, column):
		return self.pixels[row, column]


	def save(self, file_name):
		self.image.save(file_name, "PNG")


	def set(self, row, column, colour):
		if len(colour) == 3 :
			if colour == self.transparent:
				colour = (0,0,0,0)
			else:
				colour = (colour[0], colour[1], colour[2], 255) # convert rgb to rgba
		elif len(colour) != 4:
			raise ValueError("Invalid colour: {0}".format(colour))

		self.pixels[row, column] = colour


def drawPalette(palette):
	box_size = 16
	img_size = 2
	while img_size*img_size < len(palette):
		img_size += 1
	
	img = AFU.Image.Image(img_size*box_size,img_size*box_size)
	
	for i,colour in enumerate(palette):
		row = i % img_size
		col = i // img_size
		for x in range(row*box_size, (row+1)*box_size):
			for y in range(col*box_size, (col+1)*box_size):
				img.set(colour, x, y)
	
	return img


def export(name, afu_image):
	if afu_image != None:
		png_image = PILImage(afu_image)
		png_image.save("{0}.png".format(name))


def exportVideo(video_path, output_file_name):
	"""Export every frame of an FVF video as a PNG: <name>.<frame number>.png"""
	video = AFU.fvf(video_path)
	decoder = AFU.Video.FvfDecoder(video)
	width = video["image_header"]["width"]
	height = video["image_header"]["height"]
	for i,rgb in enumerate(decoder.frames()):
		PIL_Image.frombytes("RGB", (width, height), rgb).save("{}.{:05}.png".format(output_file_name, i), "PNG")


def getFilePath(file_name, image_path, argument):
	if argument is not None:
		return argument
	file_path = image_path.with_name(file_name)
	if file_path.is_file():
		return file_path
	file_path = Path(file_name)
	if file_path.is_file():
		return file_path
	return None


def main():

	parser = ArgumentParser()
	parser.add_argument("image_file", type=Path, help="Path to the image file")
	parser.add_argument("-p", "--palette", type=Path, help="Path to standard.pal")
	parser.add_argument("-b", "--background", type=Path, help="Path to a background image on which the sprite is drawn (required for Sprites and Fonts)")
	parser.add_argument("-o", "--output_dir", type=Path, help="Output directory to place images in", default=".")
	args = parser.parse_args()

	output_file_name = args.output_dir.joinpath(args.image_file.name)

	file_type = AFU.identify( args.image_file )

	if file_type == AFU.FileType.SPRITE:

		if args.background is None:
			print("Path to background image required for sprite but not provided.")
			parser.print_help()
			return

		afu_sprite = AFU.sprite(args.image_file, args.background, args.palette)
		for offset,image in afu_sprite["images"].items():
			export("{0}.{1}".format(output_file_name, offset), image["image"])

	elif file_type == AFU.FileType.IMG_BACKGROUND:
		afu_background = AFU.background(args.image_file)
		export(output_file_name, afu_background["image"])

	elif file_type == AFU.FileType.FONT:
		afu_font = AFU.font(args.image_file, args.background, args.palette)
		for char,afu_character in afu_font["chars"].items():
			export("{0}.{1}".format(output_file_name,ord(char)), afu_character["image"])
		
		try:
			afu_text = AFU.text(afu_font, "Star Trek: The Next Generation")
		except ValueError:
			afu_text = AFU.text(afu_font, "STAR TREK: THE NEXT GENERATION")
		export("{0}.text".format(output_file_name), afu_text)

	elif file_type == AFU.FileType.IMG_GIF:
		img = AFU.Graphics.imgPil(args.image_file) ############################################################################################
		img.save("{}.png".format(output_file_name), "PNG")

	elif file_type == AFU.FileType.IMG_LBM:
		img = AFU.lbm(args.image_file)["image"]
		export(output_file_name, img)

	elif file_type == AFU.FileType.IMG_MENU:
		afu_menu = AFU.mrg(args.image_file, args.background, args.palette)
		for i,image in enumerate(afu_menu):
			export("{}.{}".format(output_file_name, i), image)
	
	elif file_type == AFU.FileType.CURSOR:
		cursors = AFU.cursor(args.image_file, AFU.Palette.getGlobalPalettePath(args.image_file, args.palette))
		for cursor in cursors:
			export(output_file_name.with_name(cursor.name), cursor)

	elif file_type == AFU.FileType.DATABASE_COMPUTER:
		background_path = getFilePath("compupnl.ast", args.image_file, args.background)
		if background_path is None:
			print("Path to background image required for computer database, but was not provided and could not be guessed.")
			parser.print_help()
			return

		palette = AFU.Palette.fullPalette(background_path, AFU.Palette.getGlobalPalettePath(args.image_file, args.palette))

		computer = AFU.computerDb(args.image_file)
		for offset,entry in computer.items():
			if "image" in entry:
				image = AFU.Image.Image(entry["image"]["width"], entry["image"]["height"])
				for i,b in enumerate(entry["image"]["data"]):
					image.set(palette[b], i)
				image.export("{}.{}.png".format(output_file_name, offset))
	elif file_type == AFU.FileType.PALETTE:
		image = drawPalette( AFU.pal(args.image_file) )
		image.export("{}.png".format(output_file_name))

	elif file_type == AFU.FileType.VIDEO:
		exportVideo(args.image_file, output_file_name)
		return

	else:
		print("Unsupported file type: {}".format(file_type))



if __name__ == "__main__":
	main()
