"""KDP rules the checker uses, each with its status.
VERIFIED = read on the official KDP help page named, 2026-11-11.
UNVERIFIED = remembered or third-party; the checker only WARNs about these, never claims PASS."""
VERIFIED = {
 "pages_min_max": ("24-828 shown for paperback trim sizes; exact range depends on ink/paper/trim, so a pass is not proof",
                   "https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6"),
 "bleed_in": (0.125, "https://kdp.amazon.com/en_US/help/topic/G201857950"),
 "min_dpi": (300, "https://kdp.amazon.com/en_US/help/topic/G201857950 and https://kdp.amazon.com/en_US/help/topic/G202169030"),
 "embed_fonts": ("Embed all fonts and images in your native file", "https://kdp.amazon.com/en_US/help/topic/G201857950"),
 "title_subtitle": ("Your title and subtitle together must be fewer than 200 characters", "https://kdp.amazon.com/en_US/help/topic/G201097560"),
 "spine_white_paper_per_page_in": (0.002252, "https://kdp.amazon.com/en_US/help/topic/G201857950"),
}
UNVERIFIED = [
 "Inside/outside margin sizes for this page count (KDP sets minimums by page count; confirm in KDP's previewer)",
 "Keyword count/length and category rules",
 "Spine text minimum page count and barcode area size on the back cover",
 "Whether KDP accepts 8.5x11 black-and-white at the printing cost you expect (use KDP's own price calculator)",
 "KDP Terms on automated account access: official page not readable by our fetcher; no automation of KDP pages is included in this kit",
]
