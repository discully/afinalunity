import struct
from AFU.File import File


_PALETTE_FRAME_COUNT = 112
_MICROSECONDS_PER_FRAME = 66666 # 15fps


def _readFileHeader(f):
	header = {}
	header["_size"] = f.size()
	header["_offset_header"] = f.pos()
	assert(f.readStringBuffer(4) == "FVF ")
	header["unknown_0"] = [f.readUInt32() for x in range(3)]
	header["offset_block_0"] = f.readUInt32()
	header["offset_block_n"] = f.readUInt32()
	header["offset_image_header"] = f.readUInt32()
	header["offset_audio_header"] = f.readUInt32()
	header["unknown_1"] = [f.readUInt8() for x in range(64)]
	return header


def _readImageHeader(f):
	header = {}
	header["_offset"] = f.pos()
	header["size_header"] = f.readUInt16()
	assert(header["size_header"] == 0x28)
	header["unknown_0"] = f.readUInt16()
	assert(header["unknown_0"] == 0x1)
	header["bpp"] = f.readUInt16()
	assert(header["bpp"] == 0x10)
	header["width"] = f.readUInt16()
	header["height"] = f.readUInt16()
	header["micros_per_frame"] = f.readUInt32() # microseconds per frame = 66666 = 15fps
	assert(header["micros_per_frame"] == _MICROSECONDS_PER_FRAME)
	assert(f.readUInt32() == 0x0)
	header["n_frames"] = f.readUInt32()
	assert(f.readUInt32() == 0x0)
	header["unknown_4"] = f.readUInt16()
	assert(header["unknown_4"] == 0x18)
	header["palette_frame_count"] = f.readUInt8() # palette_entry_count (always 112?)
	assert(header["palette_frame_count"] == _PALETTE_FRAME_COUNT)
	header["palette_header_count"] = f.readUInt8() # header palette count (always 15?)
	header["palette_offset"] = f.readUInt32() # header palette offset
	header["unknown_5"] = [f.readUInt8() for x in range(2)]
	assert(f.readUInt32() == 0x0)
	assert(f.pos() == header["_offset"] + header["size_header"])
	return header


def _readPalette(f, n_entries):
	palette = []
	for i in range(n_entries):
		r = f.readUInt8() * 4
		g = f.readUInt8() * 4
		b = f.readUInt8() * 4
		palette.append((r, g, b))
	return palette


def _readAudioHeader(f):
	header = {}
	header["_offset"] = f.pos()

	assert(f.readUInt16() == 0x0)
	header["compression"] = f.readUInt16()
	header["n_channels"] = f.readUInt16()
	header["bits_per_sample"] = f.readUInt16()
	header["sample_rate"] = f.readUInt16()
	assert(f.readUInt16() == 0x0)
	assert(f.readUInt16() == 0x0)
	assert(f.readUInt16() == 0x0)
	header["unknown_0"] = f.readUInt16()

	assert(header["compression"] == 0x1)
	assert(header["n_channels"] == 0x1)
	assert(header["bits_per_sample"] == 0x8)
	assert(header["sample_rate"] == 22050)
	assert(header["unknown_0"] == 0x2)

	return header


def _readBlockHeader(f):
	header = {}
	header["_offset"] = f.pos()
	header["size_header"] = f.readUInt16()
	assert(header["size_header"] == 0x10)
	header["n_frames"] = f.readUInt16()
	header["size_previous_block"] = f.readUInt32()
	header["size_current_block"] = f.readUInt32()
	header["size_next_block"] = f.readUInt32()
	return header


def _readFrameHeader(f):
	header = {}
	header["_offset"] = f.pos()

	header["size_header"] = f.readUInt16()
	assert(header["size_header"] == 0x18)
	header["size"] = f.readUInt32()
	header["offset_image"] = f.readUInt32()
	header["offset_palette"] = f.readUInt32()
	header["offset_audio"] = f.readUInt32()
	assert(f.readUInt32() == 0x0)
	header["unknown_2"] = [f.readUInt8() for x in range(2)]

	assert(header["_offset"] + header["size_header"] == f.pos())
	return header


def _readFrameImageHeader(f):
	header = {}
	header["_offset"] = f.pos()
	assert(f.readUInt16() == 0x0)
	header["flags"] = f.readUInt16()
	assert(header["flags"] & 0x8 == 0)
	assert(header["flags"] in (0x0, 0x5, 0x4))
	header["motion_vector_table_size"] = f.readUInt16()
	assert(header["motion_vector_table_size"] in (0, 16))
	header["motion_vector_table"] = [f.readUInt16() for x in range(header["motion_vector_table_size"])]
	return header


def _readFrameImage(f, image):
	image["_offset_data"] = f.pos()
	image["data"] = [f.readUInt8() for i in range(image["size_data"])]



def _readFrame(f, i_block, i_frame):
	frame = {}
	# TODO: This is termporary to aid development. Remove later.
	frame["_index"] = "{:02}_{:02}".format(i_block, i_frame)

	frame |= _readFrameHeader(f)
	
	if frame["offset_image"] != 0:
		assert(f.pos() == frame["_offset"] + frame["offset_image"])
		image_size = f.readUInt16()
		frame["image"] = _readFrameImageHeader(f)
		if frame["image"]["flags"] & 0x1:
			assert(i_block == 0 and i_frame == 0)
		
		image_data_size = image_size - 6 - ( frame["image"]["motion_vector_table_size"] * 2)

		frame["image"]["size_data"] = image_data_size
		_readFrameImage(f, frame["image"])

	if frame["offset_palette"] != 0:
		assert(f.pos() == frame["_offset"] + frame["offset_palette"])
		# TODO: use _readPalette
		size_palette = _PALETTE_FRAME_COUNT * 3
		frame["palette"] = [ [f.readUInt8() for i in range(3)] for j in range(_PALETTE_FRAME_COUNT)]
	
	if frame["offset_audio"] != 0:
		assert(f.pos() == frame["_offset"] + frame["offset_audio"])
		audio_size = f.readUInt32()
		frame["audio"] = [f.readUInt8() for i in range(audio_size)]
	
	assert(f.pos() == frame["_offset"] + frame["size"])

	return frame


def _readBlock(f, i_block):
	block = _readBlockHeader(f)

	block_end = block["_offset"] + block["size_current_block"]
	block["frames"] = []

	for i in range(block["n_frames"]):

		frame = _readFrame(f, i_block, i)
		assert(f.pos() == frame["_offset"] + frame["size"])

		block["frames"].append(frame)

	unknown_extra = []
	while f.pos() < block_end:
		unknown_extra.append(f.readUInt8())
	block["_unknown_extra_size"] = len(unknown_extra)

	return block


def fvf(file_path):
	f = File(file_path)

	video = _readFileHeader(f)
	
	assert(f.pos() == video["offset_image_header"])
	video["image_header"] = _readImageHeader(f)

	assert(f.pos() == video["image_header"]["palette_offset"])
	video["palette"] = _readPalette(f, video["image_header"]["palette_header_count"])

	assert(f.pos() == video["offset_audio_header"])
	video["audio_header"] = _readAudioHeader(f)

	while f.pos() < video["offset_block_0"]:
		assert(f.readUInt8() == 0x0)

	video["blocks"] = []

	next = True
	while next:
		offset = f.pos()
		block = _readBlock(f, len(video["blocks"]))
		assert(f.pos() == offset + block["size_current_block"])
		video["blocks"].append(block)
		next = block["size_next_block"] > 0

	assert(f.eof())


	

	return video


# The decoder works on 320x200 images only. Block ids 0-3999 are the 4x4 luma blocks,
# and 4000-5999 are the two colour planes (4000-4999 and 5000-5999).
_WIDTH = 320
_HEIGHT = 200
_N_LUMA_BLOCKS = 4000
_N_BLOCKS = 6000

# The lookup tables are padded beyond _N_BLOCKS, because the 8x8 operations touch
# the block status 81 entries beyond that of the block they were decoded for.
_TABLE_SIZE = 6200

# The decoder has four buffers (luma front/back, colour front/back).
# The codec deliberately reads across buffer boundaries (offsets into the back buffer can
# run off its end), so all four live in one contiguous bytearray, addressed by integer
# base offsets. The padding after them covers the furthest such read.
_LUMA_FRONT_BASE = 0
_LUMA_BACK_BASE = 64000
_COLOUR_FRONT_BASE = 128000
_COLOUR_BACK_BASE = 160000
_MEMORY_SIZE = 229000

_TABLE1_X = [0, 4, 0, 4, 8, 0xc, 8, 0xc, 0, 4, 0, 4, 8, 0xc, 8, 0xc]
_TABLE1_Y = [0, 0, 4, 4, 0, 0, 4, 4, 8, 8, 0xc, 0xc, 8, 8, 0xc, 0xc]

_TABLE2_X = [0, 1, 0, 1, 2, 3, 2, 3, 0, 1, 0, 1, 2, 3, 2, 3]
_TABLE2_Y = [0, 0, 1, 1, 0, 0, 1, 1, 2, 2, 3, 3, 2, 2, 3, 3]


def _setupSubsetBlockIdToOffset(table, index, counter, width, size, count, base, halved):
    n_x = width // size
    if halved:
        n_x //= 2
    for i in range(n_x):
        for j in range(count):
            table[index] = base + (i * size) + _TABLE1_X[j] + (counter + _TABLE1_Y[j]) * width
            index += 1
    return index


def _setupBlockIdToOffset():
    """Byte offset within its (luma or colour) buffer of each block"""
    table = [0] * _TABLE_SIZE
    index = 0
    for counter in range(0, 192, 16):
        index = _setupSubsetBlockIdToOffset(table, index, counter, 320, 16, 16, 0, False)
    index = _setupSubsetBlockIdToOffset(table, index, 192, 320, 16, 8, 0, False)
    for counter in range(0, 96, 8):
        index = _setupSubsetBlockIdToOffset(table, index, counter, 320, 16, 8, 0, True)
    index = _setupSubsetBlockIdToOffset(table, index, 96, 320, 8, 2, 0, True)
    for counter in range(0, 96, 8):
        index = _setupSubsetBlockIdToOffset(table, index, counter, 320, 16, 8, 160, True)
    index = _setupSubsetBlockIdToOffset(table, index, 96, 320, 8, 2, 160, True)
    return table


def _setupSubsetBlockStatusLookup(table, index, counter, width, size, count, base, halved):
    n_x = width // (size * 4)
    if halved:
        n_x //= 2
    for i in range(n_x):
        for j in range(count):
            table[index] = base + (i * size) + _TABLE2_X[j] + ((_TABLE2_Y[j] + counter // 4) * width) // 4
            index += 1
    return index


def _setupBlockStatusLookup():
    """Index into the block status array of each block"""
    table = [0] * _TABLE_SIZE
    index = 0
    for counter in range(0, 192, 16):
        index = _setupSubsetBlockStatusLookup(table, index, counter, 320, 4, 16, 0, False)
    index = _setupSubsetBlockStatusLookup(table, index, 192, 320, 4, 8, 0, False)
    for counter in range(200, 296, 8):
        index = _setupSubsetBlockStatusLookup(table, index, counter, 320, 4, 8, 0, True)
    index = _setupSubsetBlockStatusLookup(table, index, 296, 320, 2, 2, 0, True)
    for counter in range(200, 296, 8):
        index = _setupSubsetBlockStatusLookup(table, index, counter, 320, 4, 8, 40, True)
    index = _setupSubsetBlockStatusLookup(table, index, 296, 320, 2, 2, 40, True)
    return table


def _setupModifyLookup():
    """Brightness adjustment: table[(modifier << 8) + pixel] is the adjusted pixel"""
    table = bytearray(32768)
    index = 0
    for i in range(-64, 64):
        for j in range(256):
            x = (4 * i) + ((3 * j + 2) >> 2)
            table[index] = min(max(x, 0), 0xff)
            index += 1
    return table


def _setupBlockLookup():
    """Offset of a pixel in the back buffer, from its (even) position in the packed form used in the stream"""
    table = [0] * 16384 # the highest index used is 0x7FFE // 2
    for x in range(0, _WIDTH, 2):
        for y in range(0, _HEIGHT, 2):
            table[(x + (_WIDTH // 2) * y) // 2] = x + _WIDTH * y
    return table


class FvfDecoder:
    """Decodes the frames of an FVF video into RGB images.

    It is created from the dict returned by `fvf()`, and the frames must be decoded in order,
    since each is encoded relative to the ones before it.
    """

    def __init__(self, video):
        image_header = video["image_header"]
        if (image_header["width"], image_header["height"]) != (_WIDTH, _HEIGHT):
            raise ValueError("Only {}x{} videos are supported, not {}x{}".format(_WIDTH, _HEIGHT, image_header["width"], image_header["height"]))

        self.video = video

        self._mem = bytearray(b"\xAB") * _MEMORY_SIZE
        self._front = _LUMA_FRONT_BASE
        self._back = _LUMA_BACK_BASE
        self._colour_front = _COLOUR_FRONT_BASE
        self._colour_back = _COLOUR_BACK_BASE

        self._block_status = bytearray(_TABLE_SIZE)
        self._motion_vectors = bytearray(256 * 2)
        self._curr_status = 2

        self._modify_lookup = _setupModifyLookup()
        self._block_id_to_offset = _setupBlockIdToOffset()
        self._block_status_lookup = _setupBlockStatusLookup()
        self._block_lookup = _setupBlockLookup()

        # Blocks which haven't changed aren't redrawn, so the image has to persist between frames
        self._surface = bytearray(_WIDTH * _HEIGHT * 3)


    def frames(self):
        """Generator which decodes every frame of the video, in order, yielding each as RGB bytes (width * height * 3)"""
        rgb = bytes(self._surface)
        for block in self.video["blocks"]:
            for frame in block["frames"]:
                if "image" in frame:
                    rgb = self.decodeImage(frame["image"])
                # a frame without an image leaves the previous one on screen
                yield rgb


    def decodeImage(self, image):
        """Decode one frame's `image` (as found in the dict from `fvf()`), and return it as RGB bytes (width * height * 3)"""
        flags = image["flags"]
        if flags & 0x8:
            raise ValueError("Unsupported frame flags: {:#x}".format(flags))

        motion_vector_table = image["motion_vector_table"]
        data = bytes(image["data"])

        was_front = self._front
        was_colour_front = self._colour_front

        self._decodeData(flags, motion_vector_table, data)

        if flags & 0x1:
            # the first frame is iteratively rendered
            was_front = self._front
            was_colour_front = self._colour_front
            for i in range(15):
                self._decodeData(flags, motion_vector_table, data)

        self._compose(was_front, was_colour_front)

        self._curr_status = 3 if flags & 0x4 else 2

        return bytes(self._surface)


    def _compose(self, front, colour_front):
        """Combine the luma and colour buffers into the RGB surface, skipping blocks which are unchanged"""
        mem = self._mem
        surface = self._surface
        block_status = self._block_status
        i_block = 0

        for y in range(_HEIGHT // 4):
            src_row = front + y * 4 * 320
            src_colour_row = colour_front + y * 640
            target_row = y * 4 * 320 * 3

            for x in range(_WIDTH // 4):
                if block_status[i_block] != 0x0F:
                    src = src_row + x * 4
                    src_colour = src_colour_row + x * 2
                    target = target_row + x * 4 * 3

                    for j in range(4):
                        luma = src + j * 320
                        colour = src_colour + (320 if j > 1 else 0)

                        # Each pixel is (colour1, luma, colour2), and each colour is shared by two pixels
                        colour1 = mem[colour]
                        colour2 = mem[colour + 160]
                        surface[target + 0] = colour1
                        surface[target + 1] = mem[luma]
                        surface[target + 2] = colour2
                        surface[target + 3] = colour1
                        surface[target + 4] = mem[luma + 1]
                        surface[target + 5] = colour2

                        colour1 = mem[colour + 1]
                        colour2 = mem[colour + 161]
                        surface[target + 6] = colour1
                        surface[target + 7] = mem[luma + 2]
                        surface[target + 8] = colour2
                        surface[target + 9] = colour1
                        surface[target + 10] = mem[luma + 3]
                        surface[target + 11] = colour2

                        target += 320 * 3

                i_block += 1


    def _decodeData(self, flags, motion_vector_table, d):
        """Decode the compressed data `d` of a frame into the front buffers, using the back buffers as reference"""
        mem = self._mem

        front = self._front
        back = self._back
        colour_front = self._colour_front
        colour_back = self._colour_back

        # This frame is decoded with the buffers as they are now. A swap only takes effect for the next call.
        if (flags & 0x1) or (flags & 0x4):
            self._front, self._back = back, front
            self._colour_front, self._colour_back = colour_back, colour_front

        for i, motion_vector in enumerate(motion_vector_table):
            struct.pack_into('<H', self._motion_vectors, i * 2, motion_vector)

        block_id_to_offset = self._block_id_to_offset
        block_status_lookup = self._block_status_lookup
        block_status = self._block_status
        block_lookup = self._block_lookup
        modify_lookup = self._modify_lookup
        curr_status = self._curr_status
        motion_vectors = self._motion_vectors

        p = 0
        curr_block_id = 0
        block_limit = _N_LUMA_BLOCKS
        pass1 = True
        our_front = front
        our_back = back

        def copy4(dest, src):
            for i in range(0, 320 * 4, 320):
                mem[dest + i : dest + i + 4] = mem[src + i : src + i + 4]

        while pass1 or curr_block_id < block_limit:
            if curr_block_id >= block_limit:
                assert(pass1 and curr_block_id == block_limit)
                # switch to the colour buffers
                our_front = colour_front
                our_back = colour_back
                block_limit = _N_BLOCKS
                pass1 = False

            byte0 = d[p]
            case_type = byte0 & 0x7

            # 4x4 block, copied from the back buffer, optionally mirrored, with a brightness modifier
            if case_type <= 3:
                info = d[p] | (d[p + 1] << 8) | (d[p + 2] << 16) | (d[p + 3] << 24)
                p += 3
                modifier = (info << 5) & 0x7F00
                src_block = (info >> 9) & 0x7FFE
                src_base = our_back + block_lookup[src_block // 2]
                dest_base = our_front + block_id_to_offset[curr_block_id]

                for i in range(4):
                    dest = dest_base + 320 * i
                    if case_type == 0:
                        src = src_base + 640 * i
                    elif case_type == 1:
                        src = src_base + 640 * i + 6
                    elif case_type == 2:
                        src = src_base + 640 * (3 - i)
                    else:
                        src = src_base + 640 * (3 - i) + 6
                    for j in range(4):
                        mem[dest] = modify_lookup[modifier + mem[src]]
                        dest += 1
                        src += 2 if case_type in (0, 2) else -2

                block_status[block_status_lookup[curr_block_id]] = 0
                curr_block_id += 1

            # a run of blocks unchanged from the back buffer
            elif case_type == 4:
                count = (byte0 >> 3) & 0x1F
                p += 1
                for i in range(count + 1):
                    status = block_status_lookup[curr_block_id]
                    if block_status[status] & 2:
                        # already been rendered
                        block_status[status] = 3
                    else:
                        block_status[status] = curr_status
                        offset = block_id_to_offset[curr_block_id]
                        copy4(our_front + offset, our_back + offset)
                    curr_block_id += 1

            # a run of blocks copied from the back buffer, displaced by an entry in the motion vector table
            elif case_type == 5:
                motion_vector = struct.unpack_from('<h', motion_vectors, ((byte0 >> 4) & 0xF) * 2)[0]
                if (byte0 >> 3) & 1:
                    count = d[p + 1] + 1
                    p += 2
                else:
                    count = 0
                    p += 1
                for i in range(count + 1):
                    offset = block_id_to_offset[curr_block_id]
                    copy4(our_front + offset, our_back + offset + motion_vector)
                    block_status[block_status_lookup[curr_block_id]] = 0
                    curr_block_id += 1

            # 4x4 block of pixels given directly in the stream
            elif case_type == 6:
                p += 1
                dest = our_front + block_id_to_offset[curr_block_id]
                for i in range(0, 320 * 4, 320):
                    mem[dest + i : dest + i + 4] = d[p : p + 4]
                    p += 4
                block_status[block_status_lookup[curr_block_id]] = 0
                curr_block_id += 1

            elif case_type == 7:
                subtype = (byte0 & 0x78) >> 3

                # 8x8 block, copied from the back buffer, flipped/mirrored/transposed, with a brightness modifier,
                # and optionally one of its 4x4 blocks replaced with another operation
                if subtype <= 7:
                    p += 1
                    modifier_byte = d[p]
                    p += 1
                    src_block_info = d[p] | (d[p + 1] << 8)
                    p += 2

                    recursive = (modifier_byte & 0x80) != 0
                    modifier = (modifier_byte << 8) & 0x7F00
                    recursive_offset = (src_block_info >> 14) & 0x3 if recursive else 0
                    src_block = src_block_info & 0x3FFF
                    src_base = our_back + block_lookup[src_block]
                    dest_base = our_front + block_id_to_offset[curr_block_id]

                    for i in range(8):
                        if subtype == 0:
                            src = src_base + 640 * i
                        elif subtype == 1:
                            src = src_base + 640 * i + 14
                        elif subtype == 2:
                            src = src_base + 640 * (7 - i)
                        elif subtype == 3:
                            src = src_base + 640 * (7 - i) + 14
                        elif subtype == 4:
                            src = src_base + 2 * i
                        elif subtype == 5:
                            src = src_base + 2 * (7 - i)
                        elif subtype == 6:
                            src = src_base + 640 * 7 + 2 * i
                        else:
                            src = src_base + 640 * 7 + 2 * (7 - i)
                        dest = dest_base + 320 * i
                        for j in range(8):
                            mem[dest] = modify_lookup[modifier + mem[src]]
                            dest += 1
                            if subtype in (0, 2):
                                src += 2
                            elif subtype in (1, 3):
                                src -= 2
                            elif subtype in (4, 5):
                                src += 640
                            else:
                                src -= 640

                    status = block_status_lookup[curr_block_id]
                    block_status[status] = block_status[status + 1] = block_status[status + 80] = block_status[status + 81] = 0

                    if recursive:
                        temp_block_id = curr_block_id + recursive_offset
                        subsubtype = d[p] & 0x7

                        if subsubtype <= 3:
                            info = d[p] | (d[p + 1] << 8) | (d[p + 2] << 16) | (d[p + 3] << 24)
                            p += 3
                            recursive_modifier = (info << 5) & 0x7F00
                            recursive_src_block = (info >> 9) & 0x7FFE
                            src_base = our_back + block_lookup[recursive_src_block // 2]
                            dest_base = our_front + block_id_to_offset[temp_block_id]
                            for i in range(4):
                                dest = dest_base + 320 * i
                                if subsubtype == 0:
                                    src = src_base + 640 * i
                                elif subsubtype == 1:
                                    src = src_base + 640 * i + 6
                                elif subsubtype == 2:
                                    src = src_base + 640 * (3 - i)
                                else:
                                    src = src_base + 640 * (3 - i) + 6
                                for j in range(4):
                                    mem[dest] = modify_lookup[recursive_modifier + mem[src]]
                                    dest += 1
                                    src += 2 if subsubtype in (0, 2) else -2

                        elif subsubtype == 4:
                            p += 1
                            block_status[block_status_lookup[temp_block_id]] |= curr_status
                            offset = block_id_to_offset[temp_block_id]
                            copy4(our_front + offset, our_back + offset)

                        elif subsubtype == 5:
                            # this offset is in bytes, not entries
                            motion_vector = struct.unpack_from('<h', motion_vectors, (d[p] >> 3) & 0x1F)[0]
                            p += 1
                            offset = block_id_to_offset[temp_block_id]
                            copy4(our_front + offset, our_back + offset + motion_vector)

                        elif subsubtype == 6:
                            p += 1
                            dest = our_front + block_id_to_offset[temp_block_id]
                            for i in range(0, 320 * 4, 320):
                                mem[dest + i : dest + i + 4] = d[p : p + 4]
                                p += 4

                        else:
                            raise ValueError("Unsupported sub-subtype: {}".format(subsubtype))

                        if subsubtype not in (4, 5):
                            block_status[block_status_lookup[temp_block_id]] = 0

                    curr_block_id += 4

                # a longer run of blocks unchanged from the back buffer
                elif subtype == 12:
                    count = d[p + 1] | (d[p + 2] << 8)
                    if d[p] & 0x80:
                        p += 3
                        count += 0x120
                    else:
                        p += 2
                        count = (count & 0xFF) + 0x20
                    for i in range(count + 1):
                        status = block_status_lookup[curr_block_id]
                        if block_status[status] & 2:
                            # already been rendered
                            block_status[status] = 3
                        else:
                            block_status[status] = curr_status
                            offset = block_id_to_offset[curr_block_id]
                            copy4(our_front + offset, our_back + offset)
                        curr_block_id += 1

                # two pixels (in two rows), given directly in the stream
                elif subtype == 15:
                    p += 1
                    offset = d[p] | (d[p + 1] << 8)
                    p += 2
                    mem[our_front + offset : our_front + offset + 2] = d[p : p + 2]
                    mem[our_front + offset + 320 : our_front + offset + 322] = d[p + 2 : p + 4]
                    p += 4

                else:
                    raise ValueError("Unsupported subtype: {}".format(subtype))

        # Propagate the colour status to the luma blocks it covers
        colour_index = _N_LUMA_BLOCKS
        luma_index = 0
        for y in range(25):
            for x in range(40):
                status = (block_status[colour_index] & block_status[colour_index + 40]) << 2
                block_status[luma_index] |= status
                block_status[luma_index + 1] |= status
                block_status[luma_index + 80] |= status
                block_status[luma_index + 81] |= status
                luma_index += 2
                colour_index += 1
            luma_index += 80
            colour_index += 40
