from argparse import ArgumentParser
from pathlib import Path
import os
import subprocess
import tempfile
import AFU


def _exportVideo(input_file_path, output_dir, scale, crf):
	video = AFU.fvf(input_file_path)
	decoder = AFU.Video.FvfDecoder(video)

	width = video["image_header"]["width"]
	height = video["image_header"]["height"]
	fps = 1000000 / video["image_header"]["micros_per_frame"]
	audio_header = video["audio_header"]

	audio = []
	for block in video["blocks"]:
		for frame in block["frames"]:
			if "audio" in frame:
				audio += frame["audio"]
	audio = bytes(audio)

	output_file_path = output_dir.joinpath(input_file_path.name + ".mp4")

	# The audio goes via a temporary file (not a pipe), and the file is closed before ffmpeg opens it, so this works on Windows
	audio_file = tempfile.NamedTemporaryFile(suffix=".raw", delete=False)
	try:
		audio_file.write(audio)
		audio_file.close()

		command = [
			"ffmpeg", "-y", "-loglevel", "error",
			"-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "{}x{}".format(width, height), "-r", str(fps), "-i", "-",
			"-f", "u8", "-ar", str(audio_header["sample_rate"]), "-ac", str(audio_header["n_channels"]), "-i", audio_file.name,
		]
		filters = []
		if scale > 1:
			# nearest-neighbour keeps the pixels sharp
			filters.append("scale={}:{}:flags=neighbor".format(width * scale, height * scale))
		filters.append("scale=out_color_matrix=bt601:out_range=tv")
		filters.append("format=yuv420p")
		command += [
			"-vf", ",".join(filters),
			"-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
			"-colorspace", "smpte170m", "-color_primaries", "smpte170m", "-color_trc", "smpte170m",
			"-c:a", "aac", "-b:a", "128k",
			"-shortest", "-movflags", "+faststart",
			str(output_file_path),
		]

		try:
			process = subprocess.Popen(command, stdin=subprocess.PIPE)
		except FileNotFoundError:
			raise SystemExit("ffmpeg was not found. Install it and make sure it is on your PATH.")
		try:
			for rgb in decoder.frames():
				process.stdin.write(rgb)
		except BrokenPipeError:
			pass
		else:
			process.stdin.close()
		if process.wait() != 0:
			raise SystemExit("ffmpeg failed")
	finally:
		os.unlink(audio_file.name)


def main():
	parser = ArgumentParser()
	parser.add_argument("file", type=Path, nargs="+", help="Path to the .fvf file(s) to be converted")
	parser.add_argument("-o", "--output_dir", type=Path, help="Output directory to place the mp4 in", default=".")
	parser.add_argument("-s", "--scale", type=int, help="Integer factor to enlarge the video by (default 1)", default=1)
	parser.add_argument("--crf", type=int, help="H.264 quality, lower is better (default 18)", default=18)
	args = parser.parse_args()

	if args.scale < 1:
		parser.error("scale must be at least 1")

	for input_file_path in args.file:
		if AFU.identify(input_file_path) != AFU.FileType.VIDEO:
			print("{} is not a video file".format(input_file_path.name))
			continue
		_exportVideo(input_file_path, args.output_dir, args.scale, args.crf)


if __name__ == "__main__":
	main()
