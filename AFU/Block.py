import AFU.File as File
from enum import IntEnum, Enum


########################################################################################################################
# Blocks Core
########################################################################################################################


class BlockType (Enum):
	OBJECT = 0x0
	DESCRIPTION = 0x1
	USE_ENTRIES = 0x2
	GET_ENTRIES = 0x3
	LOOK_ENTRIES = 0x4
	TIMER_ENTRIES = 0x5
	CONDITION = 0x6
	ALTER = 0x7
	REACTION = 0x8
	COMMAND = 0x9
	SCREEN = 0x10
	PATH = 0x11
	# 0x12 unused?
	GENERAL = 0x13
	CONVERSATION = 0x14
	BEAMDOWN = 0x15
	TRIGGER = 0x16
	COMMUNICATE = 0x17
	CHOICE = 0x18
	# There are unused SHIP, ENCOUNTER and GAME 'apply' functions. They could correspond to these missing numbers:
	# ??? = 0x19           # An empty 'read' function exists. No blocks are in any files.
	# ??? = 0x20           # The game skips over this. No blocks are in any files.
	# ??? = 0x21           # An empty 'read' function exists. No blocks are in any files.
	# PLANET = 0x22        # Both 'read' and 'apply' functions exist. No blocks are in any files.
	LIST_END_ENTRY = 0x23
	LIST_BEGIN_ENTRY = 0x24
	BLOCK_END = 0x25
	CHOICE1 = 0x26
	CHOICE2 = 0x27
	CONV_RESPONSE = 0x28
	CONV_WHOCANSAY = 0x29
	CONV_CHANGEACT_DISABLE = 0x30
	CONV_CHANGEACT_ARM = 0x31
	CONV_CHANGEACT_ENABLE = 0x32
	CONV_CHANGEACT_LOCK = 0x33
	CONV_TEXT = 0x34
	CONV_RESULT = 0x35
	PHASER_STUN = 0x36
	PHASER_GTP = 0x37
	PHASER_KILL = 0x38
	PHASER_HEADER = 0x39
	VOICE = 0x40


# Expected Header Types
# ==
# TypeName		TypeVal		HeaderTypeVal
# Condition		0x06		0xff
# Alter			0x07		0x43
# Reaction		0x08		0x44
# Command		0x09		0x45
# Screen		0x10		0x46
# Path			0x11		0x47
#
# General		0x13		0x48
# Conversation	0x14		0x49
# Beamdown		0x15		0x4a
# Trigger		0x16		0x4b
# Communicate	0x17		0x4c
# Choice		0x18		0x4d


def _readBlockHeader(f):
	block_offset = f.pos()
	block_type = BlockType(f.readUInt8())
	assert(f.readUInt8() == 0x11)

	return {
		"_offset": block_offset,
		"type": block_type,
	}


def _readBlock(f):
	blocks = []

	more = True
	return_list = False
	while more:
		block = _readBlockHeader(f)

		handlers = {
			BlockType.OBJECT: _readObject,
			BlockType.DESCRIPTION: _readDescription,
			BlockType.USE_ENTRIES: _readList,
			BlockType.GET_ENTRIES: _readList,
			BlockType.LOOK_ENTRIES: _readList,
			BlockType.TIMER_ENTRIES: _readList,
			BlockType.CONDITION: _readCondition,
			BlockType.ALTER: _readAlter,
			BlockType.REACTION: _readReaction,
			BlockType.COMMAND: _readCommand,
			BlockType.SCREEN: _readScreen,
			BlockType.PATH: _readPath,
			BlockType.GENERAL: _readGeneral,
			BlockType.CONVERSATION: _readConversation,
			BlockType.BEAMDOWN: _readBeamdown,
			BlockType.TRIGGER: _readTrigger,
			BlockType.COMMUNICATE: _readCommunicate,
			BlockType.CHOICE: _readChoice,
			BlockType.LIST_END_ENTRY: _readEmptyBlock,
			BlockType.LIST_BEGIN_ENTRY: _readListEntryBegin,
			BlockType.BLOCK_END: _readEmptyBlock,
			BlockType.CHOICE1: _readEmptyBlock,
			BlockType.CHOICE2: _readEmptyBlock,
			BlockType.CONV_RESPONSE: _readConvResponse,
			BlockType.CONV_WHOCANSAY: _readConvWhocansay,
			BlockType.CONV_CHANGEACT_DISABLE: _readChangeAction,
			BlockType.CONV_CHANGEACT_ARM: _readChangeAction,
			BlockType.CONV_CHANGEACT_ENABLE: _readChangeAction,
			BlockType.CONV_CHANGEACT_LOCK: _readChangeAction,
			BlockType.CONV_TEXT: _readConvText,
			BlockType.CONV_RESULT: _readList,
			BlockType.PHASER_STUN: _readList,
			BlockType.PHASER_GTP: _readList,
			BlockType.PHASER_KILL: _readList,
			BlockType.PHASER_HEADER: _readPhaserHeader,
			BlockType.VOICE: _readSpeechInfo,
		}

		more = handlers[block["type"]](f, block)
		
		if more:
			return_list = True
		blocks.append(block)

	if return_list:
		if blocks[-1]["type"] == BlockType.BLOCK_END:
			blocks.pop()
		return blocks

	return blocks[0]


def _readEmptyBlock(f, block):
	block["_length"] = 0
	return False


########################################################################################################################
# Standard Blocks
########################################################################################################################


def _readList(f, block):
	block["n_entries"] = f.readUInt8()
	block["entries"] = []
	for i in range(block["n_entries"]):
		_readListEntry(f, block)
	return False


def _readListEntry(f, block_entries):
	entry = []

	begin_block = _readBlock(f)
	assert(begin_block["type"] == BlockType.LIST_BEGIN_ENTRY)
	block_entries["_begin"] = begin_block

	while True:
		block = _readBlock(f)
		entry.append(block)
		t = block[0]["type"] if type(block) == list else block["type"]
		if t == BlockType.LIST_END_ENTRY:
			block_entries["_end"] = entry.pop()
			break
	
	block_entries["entries"].append(entry)


def _readListEntryBegin(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0xae)

	assert(f.readUInt16() == 9)
	[f.readUInt32() for i in range(43)] # 172 bytes of unknown data. Offsets?
	return False


########################################################################################################################
# Utilities
########################################################################################################################


class ObjectId:

	def __init__(self, id, screen=None, world=None, unused=None):
		if screen is None and world is None and unused is None:
			self.value = 0xffffffff & int(id)
		else:
			assert(unused == 0 or unused == 0xff)
			self.value = (id & 0xff) + ((screen & 0xff) << 8) + ((world & 0xff) << 16) + ((unused & 0xff) << 24)
	

	def __getitem__(self, name):
		if name == "id":
			return self.value & 0xff
		elif name == "screen":
			return (self.value >> 8) & 0xff
		elif name == "world":
			return (self.value >> 16) & 0xff
		elif name == "unused":
			return (self.value >> 24) & 0xff
		else:
			raise KeyError("ObjectId does not have '{}'".format(name))
	

	def __setitem__(self, name, value):
		if name == "id":
			self.value = (self.value & 0xffffff00) + (value & 0xff)
		elif name == "screen":
			self.value = (self.value & 0xffff00ff) + ((value & 0xff) << 8)
		elif name == "world":
			self.value = (self.value & 0xff00ffff) + ((value & 0xff) << 16)
		elif name == "unused":
			assert(value == 0x0 or value == 0xff)
			self.value = (self.value & 0x00ffffff) + ((value & 0xff) << 24)
		else:
			raise KeyError("ObjectId does not have '{}'".format(name))
	

	def __str__(self):
		return "{:06x}".format(self.value)

	def __repr__(self):
		return "ObjectId({:06x})".format(self.value)

	def __eq__(self, value):
		return self.value == value
	

	def __hash__(self):
		return self.value




def _readObjectId(f):
	obj_id = f.readUInt8()
	obj_screen = f.readUInt8()
	obj_world = f.readUInt8()
	obj_unused = f.readUInt8()
	return ObjectId(obj_id, obj_screen, obj_world, obj_unused)


def _readEntryHeader(f, expected_header_type):
	header = {}

	header["parent_id"] = _readObjectId(f)

	header["entry_index"] = f.readUInt8() # Overwritten by the game. Which entry the list belongs to, from 1. Unused (0) in timers/phasers.
	header["list_type"] = f.readUInt8() # Overwritten by the game. Which list the entry is in (0=use, 1=get, etc.)
	header["order"] = f.readUInt8() # The position in which teh block runs within its entry, from 1. (sorted by game)

	assert(f.readUInt8() == expected_header_type)

	header["stop_here"] = bool(f.readUInt8())

	# which response this entry belongs to in a conversation, or 0xffff in an object
	situation_id = f.readUInt16()
	response_id = f.readUInt16()
	header["situation_id"] = None if situation_id == 0xffff else situation_id
	header["response_id"] = None if response_id == 0xffff else response_id

	return header


def _getVoiceFile(speaker, voice, file_type=None):
	speaker_id = speaker["id"]
	# 0x20 - 0x28 indicate the speaker is on the Enterprise speaking over comms
	if speaker["world"] == 0 and speaker["screen"] == 0 and (speaker["id"] >= 0x20 and speaker["id"] <= 0x28):
		speaker_id -= 0x20
	elif speaker["world"] == 0 and speaker["screen"] == 0 and (speaker["id"] >= 0x30 and speaker["id"] <= 0x38):
		speaker_id -= 0x30
	elif speaker["world"] != 0 or speaker["screen"] != 0 or speaker["id"] > 9:
		speaker_id = 0xff

	if voice["group"] == 0xfe:
		file_name = "{1[group]:02x}{0:02x}{1[subgroup]:02x}{1[id]:02x}.vac".format(speaker_id, voice)
	elif voice["group"] == 0xfd:
		file_name = "{1[group]:02x}_{0:02x}_{1[subgroup]:02x}_{1[id]:02x}.vac".format(speaker_id, voice)
	elif not file_type is None:
		file_name = "{1[group]:02x}{2}{1[subgroup]:01x}{0:02x}{1[id]:02x}.vac".format(speaker_id, voice, file_type)
	else:
		file_name = "{1[group]:02x}{1[subgroup]:02x}{0:02x}{1[id]:02x}.vac".format(speaker_id, voice)

	return file_name


def _readVoiceId(f):
	# TODO: Rename voice id fields?
	voice_id = f.readUInt32() # phrase
	voice_group = f.readUInt32() # world
	voice_subgroup = f.readUInt16() # conversation
	return {
		"id": voice_id,
		"group": voice_group,
		"subgroup": voice_subgroup,
	}


def _getTextTargets(t):
	assert( len(t) % 4 == 0 )
	tt = { int(t[x]) : t[x+1:x+4] for x in range(0, len(t), 4) }
	return { k: "fe0{}0{}.vac".format(k,v) for k,v in tt.items() }


########################################################################################################################
# Conversation Blocks
########################################################################################################################


class ConversationResponseState (Enum):
	NONE = 0x0       # Runtime only. There is no response with this id.
	ARMED = 0x1      # Runtime only. Becomes ENABLED when a conversation starts at this situation.
	ENABLED = 0x2
	DISABLED = 0x3
	LOCKED = 0x4     # Not available, and the game will never change it to another state.

# These voice groups aren't voices. They tell the speaker to turn.
_CONV_TURNS = {0xfb: "right", 0xfc: "left"}


# A conversation file is a flat list of responses, identified by "situation_id" and "response_id".
# - When a situation is played, the responses which are ENABLED, which the speaker can say, and whose target is available,
#   are collected. If there's one it is played, if there are several the player chooses.
# - The game stores (and so lists in menus) the responses of a situation in the reverse of the order in the file.
# - Then "changes" are applied, always in the order disable, arm, enable, lock, and then the results.
# - "target_id" is who replies:
#     0x10         the away team leader
#     0x20 - 0x2f  crew member (id - 0x20) on the Enterprise
#     0x30 - 0x40  crew member (id - 0x30) who only replies if they're in the away team
#     0xffffffff   nobody


def _readConvResponse(f, block):
	block["situation_id"] = f.readUInt16()
	block["response_id"] = f.readUInt16()

	txts = f.readStringBuffer(255).split("@")
	assert(len(txts) in (1,3))
	block["text1"] = txts[0].strip()
	if len(txts) == 3:
		block["text1_vacs"] = _getTextTargets(txts[1])

	block["response_state"] = ConversationResponseState(f.readUInt8())
	f.readUInt32() # WHOCANSAY pointer
	block["unknown_108"] = f.readSInt16() # loaded by the game, but no use found
	block["next_situation"] = f.readUInt16() # 0xffff ends the conversation
	for i in range(5):
		f.readUInt32() # DISABLE, ARM, ENABLE, LOCK, and RESULT pointers
	block["target_id"] = _readObjectId(f)
	block["unknown_124"] = f.readSInt16() # loaded by the game, but no use found
	f.readUInt32() # Text pointer
	f.readUInt32() # Next response pointer
	block["voice"] = _readVoiceId(f)
	if block["voice"]["group"] in _CONV_TURNS:
		block["turn"] = _CONV_TURNS[ block["voice"]["group"] ]

	conv_changes = (BlockType.CONV_CHANGEACT_DISABLE, BlockType.CONV_CHANGEACT_ARM, BlockType.CONV_CHANGEACT_ENABLE, BlockType.CONV_CHANGEACT_LOCK)

	block["whocansay"] = []
	block["replies"] = []
	block["changes"] = []
	block["results"] = [] # if there's more than one, the game only uses the last

	while True:
		sub_block = _readBlock(f)
		t = sub_block[0]["type"] if type(sub_block) is list else sub_block["type"]
		if t == BlockType.BLOCK_END:
			break
		if t == BlockType.CONV_WHOCANSAY:
			for whocansay in sub_block:
				# TODO: this is a temporary bodge to allow the code below to set the "file" and "vac" on this object id,
				# which would fail if it's stored as an ObjectId
				#block["whocansay"].append(whocansay["who"])
				block["whocansay"].append({
					"id": whocansay["who"]["id"],
					"world": whocansay["who"]["world"],
					"screen": whocansay["who"]["screen"],
					"unused": whocansay["who"]["unused"],
				})
		elif t == BlockType.CONV_TEXT:
			block["replies"] += sub_block
		elif t in conv_changes:
			block["changes"].append(sub_block)
		elif t == BlockType.CONV_RESULT:
			block["results"].append(sub_block)
		else:
			raise ValueError("Unexpected block type: {}".format(t))

	if len(block["replies"]) == 2 and block["replies"][0]["text"][-1] == '>':
		extra = block["replies"].pop()
		block["replies"][0]["text"] = block["replies"][0]["text"][:-1] + extra["text"]

	#assert(len(block["replies"]) == 1) # w006c035.bst, w05fc034.bst
	if block["voice"]["id"] != 0xffffffff and block["voice"]["group"] != 0xcc and not "turn" in block:
		if len(block["text1"]) > 0:
			for who in block["whocansay"]:
				if block["voice"]["group"] == 0xfd:
					who["file"] = block["text1_vacs"][who["id"]]
					who["vac"] = {
						"file": block["text1_vacs"][who["id"]],
						"speaker": {"id": who["id"], "world": who["world"], "screen": who["screen"], "unused": who["unused"]},
						"voice": block["voice"],
						"text": block["text1"]
					}
				else:
					who["file"] = _getVoiceFile(who, block["voice"])
					who["vac"] = {
						"file": _getVoiceFile(who, block["voice"]),
						"speaker": {"id": who["id"], "world": who["world"], "screen": who["screen"], "unused": who["unused"]},
						"voice": block["voice"],
						"text": block["text1"]
					}
	for reply in block["replies"]:
		if len(reply["text"]) > 0 and reply["voice"]["group"] != 0xcc:
			reply["file"] = _getVoiceFile(block["target_id"], reply["voice"])
			reply["speaker"] = block["target_id"]

	return False



def _readConvWhocansay(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 8)

	# An id of 0x10 means anyone. Otherwise, the game only looks at the lowest 5 bits of the id,
	# and treats every speaker who isn't in the crew as the same.
	block["who"] = _readObjectId(f)

	f.readUInt32() # Unread. Next WHOCANSAY pointer

	return True


def _readConvText(f, block):
	block["_length"] = f.readUInt16()
	assert (block["_length"] == 0x10d)

	block["text"] = f.readStringBuffer(255)
	f.readUInt32() # Unread. Next TEXT pointer, so only non-zero in w006c035.bst, w05fc034.bst
	block["voice"] = _readVoiceId(f)

	return True


def _readChangeAction(f, block):
	assert(f.readUInt16() == 8)

	block["situation_id"] = f.readUInt16()
	block["response_id"] = f.readUInt16()
	f.readUInt32() # Unread. Next CHANGEACT pointer

	return True


########################################################################################################################
# Object Blocks
########################################################################################################################


class ObjectWalkType (Enum):
	NORMAL = 0x0
	SCALED = 0x1 # scaled with walkable polygons (e.g.characters)
	TRANSITION_SQUARE = 0x2
	ACTION_SQUARE = 0x3


def _readObject(f, block):
	block["_length"] = f.readUInt16()
	assert (block["_length"] == 0x128)

	block["object_id"] = _readObjectId(f)
	block["curr_screen"] = f.readUInt8()
	f.readUInt8() # Unread. Probably nearby junk, since it often matches the world or screen ids, but not always.
	block["width"] = f.readSInt16()
	block["height"] = f.readSInt16()
	block["x"] = f.readSInt16() # World coords
	block["y"] = f.readSInt16()
	block["z"] = f.readSInt16()
	block["universe_x"] = f.readSInt16()
	block["universe_y"] = f.readSInt16()
	block["universe_z"] = f.readSInt16()
	block["draw_order"] = f.readSInt16()  # higher values get drawn further back
	block["anim_index"] = f.readUInt16()
	block["sprite_id"] = f.readUInt16()
	block["region_id"] = f.readUInt32()
	block["flags"] = f.readUInt8()
	block["state"] = f.readUInt8()
	n_uses = f.readUInt8()
	n_gets = f.readUInt8()
	n_looks = f.readUInt8()
	block["user_controlled"] = f.readUInt8() # Always 0 in the file
	block["walk_type"] = ObjectWalkType(f.readUInt8())
	n_descriptions = f.readUInt8()
	block["name"] = f.readStringBuffer(20)
	f.readUInt32() # DESCRIPTION pointer
	block["transition"] = _readObjectId(f)
	f.readUInt32() # USE pointer
	f.readUInt32() # LOOK pointer
	f.readUInt32() # WALK pointer
	f.readUInt32() # TIME pointer
	block["skills"] = f.readUInt16()
	block["timer"] = f.readUInt16()
	block["talk"] = f.readStringBuffer(100)
	block["loc"] = [f.readUInt16() for i in range(2)]
	block["unknown_c0"] = f.readUInt32() # Unread. Could be 2x 16 bit ints.
	block["voice"] = _readVoiceId(f)
	block["exit_cursor_id"] = f.readUInt8() # 0=down, 1=left, 2=right, 3=up
	block["exit_cursor_flag"] = f.readUInt8()
	block["talk_start"] = f.readUInt8() # TODO: Are these an index for sprites to start/stop talking? 0xff is unset??
	block["talk_end"] = f.readUInt8()

	assert(f.readUInt16() == 0)
	for i in range(21):
		assert(f.readUInt32() == 0)

	block["descriptions"] = []
	if n_descriptions > 0:
		descriptions = _readBlock(f)
		assert(descriptions[0]["type"] == BlockType.DESCRIPTION)
		
		for desc in descriptions:

			if False and desc["speaker"]["id"] == 0xff:
				print(f.file_name, block["name"])
				# Looks like 0xff means use a default speaker, though I'm not sure where that's set
				# So replace with the voice id we'd expect at this point
				assert(desc["speaker"]["world"] == 0)
				assert(desc["speaker"]["screen"] == 0)
				desc["speaker"]["id"] = len(block["descriptions"])

			if desc["voice"]["id"] != 0xffffffff and desc["voice"]["group"] != 0xcc:
				desc["file"] = _getVoiceFile(desc["speaker"], desc["voice"], 'l')
			
		block["descriptions"] = descriptions
	assert(len(block["descriptions"]) == n_descriptions)

	block["uses"] = []
	block["gets"] = []
	block["looks"] = []
	block["timers"] = []
	while not f.eof():
		list_block = _readBlock(f)
		if list_block["type"] == BlockType.BLOCK_END:
			break
		elif list_block["type"] == BlockType.USE_ENTRIES:
			block["uses"] += list_block["entries"]
		elif list_block["type"] == BlockType.GET_ENTRIES:
			block["gets"] += list_block["entries"]
		elif list_block["type"] == BlockType.LOOK_ENTRIES:
			block["looks"] += list_block["entries"]
		elif list_block["type"] == BlockType.TIMER_ENTRIES:
			block["timers"] += list_block["entries"]

	assert(len(block["uses"]) == n_uses)
	assert(len(block["gets"]) == n_gets)
	assert(len(block["looks"]) == n_looks)
	assert(len(block["timers"]) <= 1) # timers can only have one result

	if False:
		for i,use in enumerate(block["uses"]):
			for entry in use:
				if type(entry) is list:
					for l in entry:
						assert(l["header"]["counter2"] == i + 1)
				else:
					print("")
					print(entry)
					if entry["type"] == BlockType.CHOICE:
						assert(entry["header"]["counter3"] == i + 1)
					else:
						assert(entry["header"]["counter2"] == i + 1)

	return False


def _readDescription(f: File, block):
	block["_length"] = f.readUInt16()
	assert (block["_length"] == 0xa5)

	# In principal, this could be an array of up to 15 speakers who could give this description.
	# In practice, there is never more than one id, and the rest are unused.
	# In three objects there are no ids... I'm guessing that means anyone can say it.
	speaker_ids = [id for id in [f.readUInt8() for i in range(15)] if id != 0xff]
	assert( len(speaker_ids) <= 1 )
	block["speaker"] = ObjectId(speaker_ids[0],0,0,0) if speaker_ids else ObjectId(0xff,0,0,0)

	block["text"] = f.readStringBuffer(150)

	voice = _readBlock(f)
	assert(voice["type"] == BlockType.VOICE)
	block["voice"] = voice["voice"]

	return True



def _readConversation(f, block):
	# Sets the state of a response in a conversation. It doesn't start the conversation.
	block["_length"] = f.readUInt16()
	assert (block["_length"] == 0x7c)
	assert(f.readUInt16() == 9)

	_readEntryHeader(f, 0x49)
	block["world_id"] = f.readUInt16()
	block["conversation_id"] = f.readUInt16()
	block["situation_id"] = f.readUInt16()
	block["response_id"] = f.readUInt16()
	block["response_state"] = ConversationResponseState(f.readUInt16())
	for i in range(99):
		assert(f.readUInt8() == 0)

	# world_id == 0xffff means current world
	# TODO: How do we get the world id in that instance? Or don't bother with this at all??
	world_id = f"{block["world_id"]:03x}" if block["world_id"] != 0xffff else "###"
	block["file"] = f"w{world_id}c{block["conversation_id"]:03d}.bst"

	return True


def _readSpeechInfo(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x0c)

	voice_id = f.readUInt32()
	voice_group = f.readUInt32()
	voice_subgroup = f.readUInt32()
	block["voice"] = {
		"id": voice_id,
		"group": voice_group,
		"subgroup": voice_subgroup,
	}

	return False


def _readCondition(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0xda)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0xff)

	block["target_id"] = _readObjectId(f)
	block["whocan"] = _readObjectId(f)

	entries = []
	for i in range(4):
		entry = {}
		entry["condition"] = _readObjectId(f)
		entry["check_x"] = f.readUInt16()
		entry["check_y"] = f.readUInt16()
		entry["check_z"] = f.readUInt16() # unused?
		entry["check_univ_x"] = f.readUInt16()
		entry["check_univ_y"] = f.readUInt16()
		entry["check_univ_z"] = f.readUInt16()
		entry["check_screen"] = f.readUInt8()
		entry["check_status"] = f.readUInt8()
		entry["check_state"] = f.readUInt8()
		entries.append(entry)
	# TODO: These are often all null, and make a lot of noise in the file. So commented out to remove the noise. Think about chekcing value then storing?
	#block["list"] = entries 

	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)

	block["how_close_x"] = f.readUInt16()
	block["how_close_y"] = f.readUInt16()

	assert(f.readUInt16() == 0xffff)

	block["how_close_dist"] = f.readUInt16()
	block["skill_check"] = f.readUInt16()

	block["counter_value"] = f.readUInt16()
	block["counter_when"] = f.readUInt8()

	for i in range(25):
		assert(f.readUInt32() == 0)

	return False


class AlterFlags (IntEnum):
	TALK_TO = 0x1
	WALK = 0x2
	INVENTORY_REMOVE = 0x4
	INVENTORY_ADD = 0x8
	ARCHIVE_REMOVE = 0x20
	ARCHIVE_ADD = 0x40
	WALK_STOP = 0x40
	DEACTIVATE = 0x80
	ACTIVATE = 0x100


def _readAlter(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x105)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0x43)
	block["target_id"] = _readObjectId(f)
	block["alter_flags"] = f.readUInt16()
	block["alter_time"] = f.readUInt16()
	assert(f.readUInt16() == 0xffff)
	block["alter_anim"] = f.readUInt16()
	block["alter_state"] = f.readUInt8()
	block["play_description"] = f.readUInt8()
	block["x_pos"] = f.readUInt16()
	block["y_pos"] = f.readUInt16()
	block["y_adjust"] = f.readUInt16()

	# these are always 0xffff inside objects..
	block["universe_x"] = f.readUInt16()
	block["universe_y"] = f.readUInt16()
	block["universe_z"] = f.readUInt16()

	block["alter_name"] = f.readStringBuffer(20)
	block["alter_hail"] = f.readStringBuffer(100)

	assert(f.readUInt32() == 0xffffffff)

	block["voice"] = _readVoiceId(f)
	assert(block["voice"]["group"] != 0xffffffff or block["voice"]["subgroup"] == 0xffff)
	assert(block["voice"]["group"] != 0xffffffff or block["voice"]["id"] == 0xffffffff)

	# talk begin/end stuff??
	block["unknown_talk1"] = f.readUInt8()
	block["unknown_talk2"] = f.readUInt8()
	assert(block["unknown_talk1"] in (0xff, 0, 1, 2, 3))
	assert(block["unknown_talk2"] in (0xff, 0, 1))

	for i in range(21):
		assert(f.readUInt32() == 0)

	if len(block["alter_hail"]) > 0 and block["voice"]["id"] != 0xffffffff:
		block["alter_hail_immediate"] = block["alter_hail"][0] == '1'
		if block["alter_hail_immediate"]:
			block["alter_hail"] = block["alter_hail"][1:]
		assert(block["play_description"] == 0)
		assert(block["unknown_talk1"] == 0xff)
		assert(block["unknown_talk2"] == 0xff)
		if not block["alter_hail"].startswith("@") and block["voice"]["group"] != 0xcc:
			block["voice_file"] = _getVoiceFile(block["target_id"], block["voice"], 't')
			block["vac"] = {
				"file": _getVoiceFile(block["target_id"], block["voice"], 't'),
				"speaker": block["target_id"],
				"voice": block["voice"],
				"text": block["alter_hail"]
			}
	return True


def _readCommand(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x84)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0x45)

	block["target_id"] = _readObjectId(f)
	block["who_id"] = _readObjectId(f) # if 0x10, use away team leader
	block["other_id"] = _readObjectId(f)

	# both usually 0xffff
	block["target_x"] = f.readUInt16()
	block["target_y"] = f.readUInt16()
	block["command_id"] = f.readUInt32() # command_id >= 2 && command_id <= 6

	for i in range(97):
		assert(f.readUInt8() == 0)

	return True


class GeneralActionType (IntEnum):
	UNKNOWN = 1
	ASTROTRIGGER = 2
	WAIT = 3
	ZEROTIMERS = 4
	SHIP_REPAIR = 7
	COMPUTER_TRICORDER = 8
	COMPUTER_VISIBLE = 9
	COMPUTER_HIDDEN = 10


def _readGeneral(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x7b)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0x48)

	block["movie_id"] = f.readUInt16()
	block["audio_id"] = f.readUInt16()
	block["unknown_18"] = f.readUInt16()
	block["_action_type_arg"] = f.readUInt16()
	block["action_type"] = block["_action_type_arg"] // 1000 # TODO: should be this but got '65' - GeneralActionType(block["_action_type_arg"] // 1000)
	block["action_arg"] = block["_action_type_arg"] % 1000
	
	for i in range(0x64):
		assert(f.readUInt8() == 0)
	
	return False


def _readScreen(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x90)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0x46)

	block["screen_id"] = f.readUInt8()
	block["entrance_id"] = f.readUInt8()
	block["advice_screen"] = f.readUInt8()
	block["advice_id"] = f.readUInt16()
	block["world_id"] = f.readUInt16()

	unknown = []
	unknown.append(f.readUInt16())
	unknown.append(f.readUInt32())
	unknown.append(f.readUInt8())
	unknown.append(f.readUInt32())
	unknown.append(f.readUInt32())
	unknown.append(f.readUInt16())
	unknown.append(f.readUInt16())
	unknown.append(f.readUInt16())
	unknown.append(f.readUInt8())
	unknown.append(f.readUInt8())
	unknown.append(f.readUInt8())
	block["unknown"] = unknown

	block["advice_time"] = f.readUInt16() # should be 1 byte???

	for i in range(24):
		assert(f.readUInt32() == 0)
	
	return False


def _readTrigger(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x78)
	assert(f.readUInt16() == 9)

	block["header"] = _readEntryHeader(f, 0x4b)
	block["trigger_id"] = f.readUInt32()
	flag = f.readUInt8()
	assert(flag in (0,1))
	block["enabled"] = flag == 1

	for i in range(25):
		assert(f.readUInt32() == 0)

	return True


class HailType (IntEnum):
	"""
	What the game does with a COMMUNICATE block. Unless stated otherwise, it's ignored in combat.
	For TACTICAL, TACTICAL_ID, and DESTROY_SHIPS the conversation_id is the id of a combat encounter.
	"""
	PROMPT_HAIL = 0x0 # 0-3 are prompts from Worf, implemented but unused in .bst files
	PROMPT_SUBSPACE = 0x1
	PROMPT_PLANET = 0x2
	PROMPT_SIGNAL = 0x3
	BRIDGE = 0x4 # conversation on the bridge, probably with the viewscreen off
	BRIDGE_VIEWSCREEN = 0x5 # conversation on the bridge, probably with the viewscreen on
	IMMEDIATE = 0x6 # conversation, as soon as the block is reached (also in combat)
	VIEWSCREEN = 0x7 # conversation on the viewscreen (also in combat)
	ANY_SCREEN = 0x8 # conversation on any screen. In combat, Worf announces it and waits for the player to hail
	TRANSPORTER = 0x9 # go to the transporter room
	TACTICAL = 0xa # go to the tactical screen
	TACTICAL_ID = 0xb # set the encounter, without going to it. In combat, stops hostilities
	COMBAT_STOP = 0xc # only in combat: stops hostilities
	COMBAT_LEAVE = 0xd # only in combat: return to the bridge
	COMBAT_WAIT = 0xe # only in combat: waits for the player to hail. Implemented but unused in .bst files
	COMBAT_START = 0xf # only in combat: starts hostilities
	DESTROY_SHIPS = 0x10 # as TACTICAL. In combat, stops hostilities and the ships are destroyed


def _readCommunicate(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x7c)
	assert(f.readUInt16() == 9)
	block["header"] = _readEntryHeader(f, 0x4c)

	# If there's a target, the game uses the conversation in the target's "talk" instead of the one here,
	# unless the type is VIEWSCREEN or ANY_SCREEN.
	block["target_id"] = _readObjectId(f)
	block["conversation_id"] = f.readUInt16()
	block["situation_id"] = f.readUInt16()
	block["hail_type"] = HailType(f.readUInt8())

	for i in range(25):
		assert(f.readUInt32() == 0)
	
	return False


def _readBeamdown(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x9f)
	assert(f.readUInt16() == 9)
	block["header"] = _readEntryHeader(f, 0x4a)

	block["world_id"] = f.readUInt16()
	block["unknown1"] = f.readUInt16()
	assert(block["unknown1"] in (0xffff, 1, 4))
	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)

	block["unknown3"] = f.readUInt16()
	assert(block["unknown3"] in (0, 0xffff))

	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)
	assert(f.readUInt16() == 0xffff)

	block["screen_id"] = f.readUInt16()
	assert(block["screen_id"] in (0,1,2,3,4,0xffff))

	assert(f.readUInt16() in (0xffff, 0, 0x60))
	assert(f.readUInt16() in (0xffff, 0x20, 0x1b))
	for i in range(3):
		assert(f.readUInt16() == 0)
		assert(f.readUInt32() == 0xffffffff)
	for i in range(51):
		assert(f.readUInt16() == 0)
	
	return False



def _readChoice(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x10b)
	assert(f.readUInt16() == 9)
	block["header"] = _readEntryHeader(f, 0x4d)

	block["x"] = f.readUInt16()
	block["y"] = f.readUInt16()

	block["question"] = f.readStringBuffer(100)
	block["choice1"] = f.readStringBuffer(16)
	block["choice2"] = f.readStringBuffer(16)

	block["object_id"] = _readObjectId(f)

	block["choice1_offset"] = f.readUInt32()
	block["choice2_offset"] = f.readUInt32()
	block["choice1_count"] = f.readUInt16()
	block["choice2_count"] = f.readUInt16()

	for i in range(25):
		assert(f.readUInt32() == 0)
	
	return False


def _readPath(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x17b)
	assert(f.readUInt16() == 9)
	block["header"] = _readEntryHeader(f, 0x47)

	block["regions_activate"] = [f.readUInt8() for i in range(4)]
	block["regions_deactivate"] = [f.readUInt8() for i in range(4)]

	block["stops"] = []
	for i in range(0x10):
		stop = {}
		stop["x"] = f.readUInt32()
		stop["y"] = f.readUInt32()
		stop["unknown0"] = f.readUInt16() # Part of an offset to the sprite index
		stop["unknown1"] = f.readUInt16()
		stop["region_id"] = f.readUInt16()
		stop["scale"] = f.readUInt16()
	
	for i in range(25):
		assert(f.readUInt32() == 0)
	
	return False


def _readReaction(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x87)
	assert(f.readUInt16() == 9)
	block["header"] = _readEntryHeader(f, 0x44)

	block["target_id"] = _readObjectId(f)
	block["dest_world"]= f.readUInt16()
	block["dest_screen"]= f.readUInt16()
	block["dest_entrance"]= f.readUInt16()
	block["target_type"]= f.readUInt8() # 0=this object, 2=away team (awake and stunned-on-screen), 5=target, 6=away team (awake only). Others not implemented.
	block["action_type"]= f.readUInt8() # If damage_amount=0, then: 0=stun, 1=kill, 2=move away team to new screen location, 3=energise transporter. If damage_amount=0x7f then heal. Else, shoot to injur.
	block["damage_amount"]= f.readUInt8()
	block["beam_type"]= f.readUInt8() # If phaser (0=no phaser beam, 1=phaser beam), if transporter (0=federation, 1=chodak)
	block["dest_x"]= f.readUInt16()
	block["dest_y"]= f.readUInt16()
	block["dest_unknown"]= f.readUInt16() # unused?

	assert(block["target_type"] in range(1, 8) or block["target_type"] == 0xff)
	if block["target_type"] != 6:
		assert(block["target_id"]["id"] == 0xff)
	else:
		assert(block["target_id"]["id"] != 0xff)
	if block["damage_amount"] == 0:
		assert(block["action_type"] <= 3 or block["action_type"] == 0xff)

	for i in range(25):
		assert(f.readUInt32() == 0)
	
	return True






########################################################################################################################
# Phaser Blocks
########################################################################################################################



def _readPhaserHeader(f, block):
	block["_length"] = f.readUInt16()
	assert(block["_length"] == 0x7e)
	start = f.pos()

	block["object_id"] = _readObjectId(f)
	block["field_0x4"] = f.readUInt16()
	block["health_max"] = f.readUInt8()
	assert(f.readUInt8() == 0)
	block["health_current"] = block["health_max"]
	block["health_unknown"] = f.readUInt8()
	assert(f.readUInt8() == 0)
	block["health_stunned"] = block["health_unknown"]
	block["field_0xd"] = f.readUInt8()
	block["field_0xe"] = f.readUInt8()
	block["field_0xb"] = f.readUInt8()
	block["field_0xc"] = f.readUInt8()

	assert(f.readUInt32() == 0)
	assert(f.readUInt32() == 0) # The game sets these to zero
	assert(f.readUInt32() == 0)

	# As far as I can tell, the game ignores the rest of this block

	assert(f.readUInt16() == 0)
	for i in range(86):
		assert(f.readUInt8() == 0)
	
	# Not sure what these are, but they're only non-zero when there are entries in the respective lists
	block["unknown_stun"] = [f.readUInt8() for i in range(4)]
	block["unknown_gtp"] = [f.readUInt8() for i in range(4)]
	block["unknown_kill"] = [f.readUInt8() for i in range(4)]

	# todo: not reading to the end?

	f.setPosition(start + block["_length"])
	return False



########################################################################################################################
# Public Functions
########################################################################################################################


def identifyObject(dir, id):
	o = getObject(dir, id)
	if o: return o[0]["name"]
	return None


def getObject(dir, id):
	name = "o_{:02x}{:02x}{:02x}.bst".format(id["world"], id["screen"], id["id"])
	path = dir.joinpath(name)
	try:
		obj = bst(path)
	except:
		return None
	return obj


def bst(file_path):
	f = File.File(file_path)

	blocks = []
	while not f.eof():
		blocks.append(_readBlock(f))

	return blocks
