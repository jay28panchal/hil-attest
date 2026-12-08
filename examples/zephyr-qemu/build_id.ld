SECTION_PROLOGUE(.note.gnu.build-id,,)
{
	__build_id_start = .;
	KEEP(*(.note.gnu.build-id))
} GROUP_LINK_IN(ROMABLE_REGION)
