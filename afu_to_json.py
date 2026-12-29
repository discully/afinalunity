from argparse import ArgumentParser
from pathlib import Path
import AFU
import json


def _stripDebugElements(x):
	if type(x) is list:
		for y in x:
			_stripDebugElements(y)
	elif type(x) is dict:
		for k in list(x.keys()):
			if type(k) is str and k.startswith("_"):
				x.pop(k)
			else:
				_stripDebugElements(x[k])

def _stripUnknownElements(x):
	if type(x) is dict:
		for k in list(x.keys()):
			if type(k) is str and k.startswith("unknown_"):
				x.pop(k)
			else:
				_stripUnknownElements(x[k])
	elif type(x) is list:
		for y in x:
			_stripUnknownElements(y)

def _stripVideoData(x):
	for block in x["blocks"]:
		for frame in block["frames"]:
			if "image" in frame and "data" in frame["image"]:
				frame["image"].pop("data")
			if "audio" in frame:
				frame.pop("audio")
			if "palette" in frame:
				frame.pop("palette")

def _stripTacticMetadata(x):
	for page in x:
		page.pop("data")
		for entry in page["entries"]:
			if "data" in entry: entry.pop("data")

def _stripSpriteAudio(file_path, x):
	for block in x["blocks"]:
		if block["name"] in ["DIGI"]:
			block.pop("audio")
			block["audio"] = f"{file_path.name}.{block["offset"]}.mac"


def afu_to_json(file_path: Path, output_path: Path, include_image_data=False, include_debug_data=False):
	file_type = AFU.identify(file_path)
	file_handler = AFU.handler(file_type)

	if file_type == AFU.FileType.SPRITE:
		data = file_handler(file_path, render=False)
	else:
		data = file_handler(file_path)

	if not include_image_data:
		if file_type == AFU.FileType.DATABASE_COMPUTER:
			for value in data.values():
				if "image" in value:
					value["image"].pop("data")

	if not include_debug_data:
		if file_type == AFU.FileType.SPRITE:
			_stripSpriteAudio(file_path, data)
		elif file_type in [AFU.FileType.CONVERSATION, AFU.FileType.OBJECT, AFU.FileType.PHASER]:
			_stripDebugElements(data)
			_stripUnknownElements(data)
		elif file_type == AFU.FileType.TACTIC:
			_stripDebugElements(data)
			_stripTacticMetadata(data)
		elif file_type == AFU.FileType.VIDEO:
			_stripVideoData(data)
		elif file_type in (AFU.FileType.G3D_MATERIAL, AFU.FileType.G3D_OBJECT):
			_stripDebugElements(data)
			_stripUnknownElements(data)

	json.dump(data, open(output_path, "w"), indent="\t", cls=AFU.Utils.Encoder)


def main():
	parser = ArgumentParser()
	parser.add_argument("file", type=Path, help="Path to the file to be converted")
	parser.add_argument("-i", "--image_data", action="store_true", help='Include image data in export of computer.db', default=False)
	parser.add_argument("-o", "--output_dir", type=Path, help="Output directory to place json in", default=".")
	parser.add_argument("-d", "--debug", action="store_true", help="Include debug data in export", default=False)
	args = parser.parse_args()

	output_path = "{}.json".format(args.output_dir.joinpath(args.file.name))

	afu_to_json(args.file, output_path, include_image_data=args.image_data, include_debug_data=args.debug)


if __name__ == "__main__":
	main()
