"""Catalog of 49+ AI Tools organized into 6 core groups according to cinema & multimedia creator specifications."""

TOOLS_CATALOG = [
    # ==========================================
    # NHÓM 1: AI PHIM (10 công cụ)
    # ==========================================
    {
        "id": "movie-review",
        "name": "AI Đánh Giá Phim",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Viết bài review, phê bình điện ảnh chuyên nghiệp, chấm điểm kịch bản, diễn xuất và hình ảnh.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🎬",
        "cover_gradient": "from-purple-900 to-indigo-900",
        "inputs": [
            {"name": "title", "label": "Tên phim / Tác phẩm", "type": "text", "placeholder": "Ví dụ: Mắt Bão 2088", "required": True},
            {"name": "synopsis", "label": "Nội dung phim / Cốt truyện", "type": "textarea", "placeholder": "Tóm tắt ngắn nội dung, nhân vật hoặc upload kịch bản...", "required": True},
            {"name": "style", "label": "Phong cách review", "type": "select", "options": ["Nhà phê bình nghệ thuật (In-depth)", "Khán giả đại chúng (Dễ hiểu, cuốn hút)", "Hài hước châm biếm (Sát muối)", "Reviewer TikTok / Short (Giật gân)", "Phân tích kỹ thuật & kỹ xảo"]},
            {"name": "length", "label": "Độ dài bài viết", "type": "select", "options": ["Ngắn gọn (300 - 500 từ)", "Tiêu chuẩn (800 - 1200 từ)", "Chuyên sâu (1500+ từ)"]},
            {"name": "language", "label": "Ngôn ngữ", "type": "select", "options": ["Tiếng Việt", "English", "Song ngữ (Việt - Anh)"]}
        ]
    },
    {
        "id": "movie-summary",
        "name": "AI Tóm Tắt Phim",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Tóm tắt phim thành bản rút gọn, trích xuất thông điệp cốt lõi và các nút thắt cốt truyện (plot twists).",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "📜",
        "cover_gradient": "from-indigo-900 to-blue-900",
        "inputs": [
            {"name": "title", "label": "Tên phim", "type": "text", "placeholder": "Tên bộ phim...", "required": True},
            {"name": "content", "label": "Toàn văn kịch bản hoặc cốt truyện", "type": "textarea", "placeholder": "Dán nội dung phim tại đây...", "required": True},
            {"name": "format", "label": "Định dạng tóm tắt", "type": "select", "options": ["3 Đoạn cốt lõi (Mở đầu - Cao trào - Kết)", "Gạch đầu dòng các sự kiện chính", "Bản tóm tắt 60 giây (Dành cho video recap)", "Phân tích diễn biến tâm lý"]}
        ]
    },
    {
        "id": "movie-script",
        "name": "AI Viết Kịch Bản Phim",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Tạo kịch bản chuẩn điện ảnh Hollywood (Master Scene Format: Slugline, Action, Character, Dialogue, Parenthetical).",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🖋️",
        "cover_gradient": "from-violet-900 to-fuchsia-900",
        "inputs": [
            {"name": "genre", "label": "Thể loại phim", "type": "select", "options": ["Khoa học viễn tưởng (Sci-fi)", "Hành động / Giật gân (Action)", "Tâm lý xã hội (Drama)", "Kinh dị / Siêu nhiên (Horror)", "Hài hước (Comedy)", "Cổ trang / Giả tưởng (Fantasy)"]},
            {"name": "logline", "label": "Ý tưởng / Logline (1-2 câu)", "type": "textarea", "placeholder": "Ví dụ: Năm 2088 tại Sài Gòn ngập nước, một nữ hacker phát hiện cơn bão nhân tạo đe dọa thành phố...", "required": True},
            {"name": "characters", "label": "Nhân vật chính", "type": "text", "placeholder": "Ví dụ: Maya (24 tuổi, hacker), Nam (30 tuổi, kỹ sư phản kháng)"},
            {"name": "scene_count", "label": "Số lượng phân cảnh kịch bản", "type": "select", "options": ["Phân đoạn mở màn (Scene 1-3)", "Toàn bộ Hồi 1 (Setup)", "Cảnh cao trào (Climax)"]}
        ]
    },
    {
        "id": "character-analysis",
        "name": "AI Phân Tích Nhân Vật",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Phân tích tâm lý học nhân vật, động cơ ngầm, điểm yếu chí mạng, xung đột nội tâm và vòng cung phát triển.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🧠",
        "cover_gradient": "from-cyan-900 to-blue-900",
        "inputs": [
            {"name": "name", "label": "Tên nhân vật", "type": "text", "placeholder": "Ví dụ: Maya Vũ", "required": True},
            {"name": "bio", "label": "Tiểu sử & Ngoại hình", "type": "textarea", "placeholder": "Mô tả xuất thân, tuổi tác, ngoại hình, nghề nghiệp...", "required": True},
            {"name": "framework", "label": "Hệ quy chiếu phân tích", "type": "select", "options": ["MBTI & Enneagram", "Mô hình Vòng cung nhân vật (Campbell Hero's Journey)", "Tháp nhu cầu Maslow & Xung đột mục tiêu", "Phân tích đối kháng (Protagonist vs Antagonist)"]}
        ]
    },
    {
        "id": "story-generator",
        "name": "AI Tạo Câu Chuyện",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Phát triển câu chuyện từ ý tưởng ban đầu thành cấu trúc 3 hồi kinh điển, đầy đủ các điểm rẽ kịch tính (Inciting Incident, Midpoint, Climax).",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "📖",
        "cover_gradient": "from-purple-950 to-pink-900",
        "inputs": [
            {"name": "prompt", "label": "Ý tưởng khởi nguồn", "type": "textarea", "placeholder": "Nhập ý tưởng câu chuyện bạn muốn phát triển...", "required": True},
            {"name": "tone", "label": "Tone điệu & Không khí", "type": "select", "options": ["U tối, nghẹt thở (Dark & Gritty)", "Hùng tráng, phiêu lưu (Epic & Adventure)", "Trầm lắng, suy tưởng (Philosophical)", "Sôi động, hài hước (Energetic & Fun)"]},
            {"name": "target_audience", "label": "Đối tượng khán giả", "type": "select", "options": ["Đại chúng (Mọi lứa tuổi)", "Gen Z / Giới trẻ 18-28", "Trưởng thành 25-45 (Mature Cinephile)"]}
        ]
    },
    {
        "id": "scene-generator",
        "name": "AI Tạo Phân Cảnh",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Phân rã câu chuyện thành danh sách phân cảnh điện ảnh chi tiết (Bối cảnh, Ánh sáng, Góc máy, SFX, Thời lượng).",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🎥",
        "cover_gradient": "from-amber-950 to-orange-900",
        "inputs": [
            {"name": "story_outline", "label": "Cốt truyện hoặc đoạn văn", "type": "textarea", "placeholder": "Dán phân đoạn bạn muốn phân cảnh...", "required": True},
            {"name": "camera_style", "label": "Phong cách quay phim", "type": "select", "options": ["Điện ảnh Hollywood (Cinematic Anamorphic)", "Phim tài liệu cầm tay (Handheld Shaky)", "Flycam góc rộng toàn cảnh (Drone Panoramic)", "Góc cận cảm xúc (Extreme Close-up)"]},
            {"name": "visual_theme", "label": "Tông màu chủ đạo", "type": "select", "options": ["Cyberpunk Neon (Xanh Cyan - Tím Magenta)", "Ấm áp hoài niệm (Warm Amber / Vintage 35mm)", "Lạnh lẽo u ám (Cold Blue / Noir Steel)", "Tự nhiên chân thực (Natural Daylight)"]}
        ]
    },
    {
        "id": "movie-translator",
        "name": "AI Dịch Phim",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Dịch kịch bản và lời thoại phim chuẩn điện ảnh, giữ nguyên khẩu khí nhân vật, vần điệu và sắc thái biểu cảm địa phương.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🌐",
        "cover_gradient": "from-emerald-950 to-teal-900",
        "inputs": [
            {"name": "source_lang", "label": "Ngôn ngữ gốc", "type": "select", "options": ["Tiếng Việt", "English", "日本語 (Japanese)", "한국어 (Korean)", "中文 (Chinese)"]},
            {"name": "target_lang", "label": "Ngôn ngữ đích", "type": "select", "options": ["English (Chuẩn Hollywood)", "Tiếng Việt (Tự nhiên đời thường)", "日本語", "한국어", "Français", "Español"]},
            {"name": "script_content", "label": "Nội dung lời thoại / Kịch bản", "type": "textarea", "placeholder": "Dán lời thoại hoặc kịch bản cần dịch thuật...", "required": True},
            {"name": "adaptation_level", "label": "Cấp độ bản địa hóa", "type": "select", "options": ["Điện ảnh tự nhiên (Giữ nhịp điệu diễn xuất)", "Sát nghĩa từng từ (Literal)", "Lóng / Tiếng lóng thế hệ trẻ (Slang & Idioms)"]}
        ]
    },
    {
        "id": "subtitle-generator",
        "name": "AI Tạo Phụ Đề",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Tạo phụ đề tự động chuẩn định dạng .SRT và .VTT kèm timecode mili-giây chính xác, đồng bộ hoàn hảo từng câu nói.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "💬",
        "cover_gradient": "from-sky-950 to-indigo-900",
        "inputs": [
            {"name": "dialogue_text", "label": "Nội dung lời thoại kèm phân cảnh", "type": "textarea", "placeholder": "Nhập danh sách lời thoại hoặc upload file âm thanh...", "required": True},
            {"name": "fps", "label": "Tốc độ khung hình (FPS)", "type": "select", "options": ["24 fps (Điện ảnh)", "30 fps (Web / Social)", "60 fps (Mượt mà)"]},
            {"name": "max_chars", "label": "Số ký tự tối đa mỗi dòng", "type": "select", "options": ["37 ký tự (Chuẩn Netflix)", "42 ký tự (Chuẩn YouTube)", "50 ký tự"]}
        ]
    },
    {
        "id": "voice-dubbing",
        "name": "AI Lồng Tiếng",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Lồng tiếng AI tự động đa nhân vật với giọng đọc truyền cảm, giàu ngữ điệu kịch tích, hỗ trợ cả nam và nữ.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🎙️",
        "cover_gradient": "from-red-950 to-rose-900",
        "inputs": [
            {"name": "script", "label": "Lời thoại cần lồng tiếng", "type": "textarea", "placeholder": "Nhập lời thoại của nhân vật...", "required": True},
            {"name": "voice", "label": "Diễn viên lồng tiếng AI", "type": "select", "options": ["Nam (Trầm ấm, hào hùng - Đạo diễn)", "Nữ (Truyền cảm, thanh lịch - Maya)", "Nam (Trẻ trung, năng động - Hacker)", "Nữ (Bí ẩn, ma mị - Trí tuệ nhân tạo)", "English (Cinematic Epic Voice)"]},
            {"name": "speed", "label": "Tốc độ đọc", "type": "select", "options": ["Chuẩn (1.0x)", "Nhanh vừa (1.1x)", "Chậm rãi, sâu lắng (0.9x)"]},
            {"name": "emotion", "label": "Cảm xúc lồng tiếng", "type": "select", "options": ["Kịch tính / Căng thẳng", "Bình thản / Kể chuyện", "Hào hứng / Khí thế", "U sầu / Lắng đọng"]}
        ]
    },
    {
        "id": "video-reedit",
        "name": "AI Dựng Lại Video",
        "group": "movie",
        "group_name": "AI Phim",
        "desc": "Gợi ý kịch bản dựng phim, điều chỉnh nhịp điệu cắt cảnh (pacing), ghép âm thanh chuyển tiếp và hiệu ứng montage.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🎞️",
        "cover_gradient": "from-fuchsia-950 to-purple-900",
        "inputs": [
            {"name": "scenes_list", "label": "Danh sách các cảnh hiện có", "type": "textarea", "placeholder": "Cảnh 1: Toàn cảnh thành phố đêm...\nCảnh 2: Maya gõ phím...\nCảnh 3: Trực thăng bay qua...", "required": True},
            {"name": "edit_pace", "label": "Nhịp điệu dựng (Pacing)", "type": "select", "options": ["Nhanh dồn dập (Fast-cut / Action Trailer)", "Vừa phải chuẩn điện ảnh (Balanced Narrative)", "Chậm rãi chất thơ (Slow-cinema / Art house)"]},
            {"name": "music_sync", "label": "Khớp nhịp điệu âm nhạc", "type": "select", "options": ["Cắt cảnh theo tiếng beat Bass", "Chuyển cảnh theo tiết tấu dồn (Drop / Rise)", "Chuyển mờ dần (Dissolve / Fade out)"]}
        ]
    },

    # ==========================================
    # NHÓM 2: AI HÌNH ẢNH (8 công cụ)
    # ==========================================
    {
        "id": "image-generator",
        "name": "AI Tạo Hình Ảnh",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Tạo hình ảnh Concept Art, Poster phim, khung hình Storyboard từ prompt chi tiết độ phân giải cao.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🎨",
        "cover_gradient": "from-blue-950 to-purple-900",
        "inputs": [
            {"name": "prompt", "label": "Mô tả hình ảnh (Prompt)", "type": "textarea", "placeholder": "Ví dụ: Futuristic rainy Saigon in 2088, neon lights reflecting on water, cinematic lighting, 8k octane render...", "required": True},
            {"name": "style", "label": "Phong cách nghệ thuật", "type": "select", "options": ["Cinematic Film Still 35mm", "Cyberpunk Neon 8K", "Anime Makoto Shinkai Style", "Concept Art Digital Matte Painting", "Dark Fantasy Oil Painting", "Photorealistic Portrait"]},
            {"name": "aspect_ratio", "label": "Tỷ lệ khung hình", "type": "select", "options": ["16:9 (Màn ảnh rộng Điện ảnh)", "9:16 (TikTok / Reels / Shorts)", "2.39:1 (Anamorphic Widescreen)", "1:1 (Vuông Instagram)", "4:3 (Classic Cinema)"]},
            {"name": "negative_prompt", "label": "Loại trừ (Negative Prompt)", "type": "text", "placeholder": "blurry, low quality, distorted, extra limbs"}
        ]
    },
    {
        "id": "image-editor",
        "name": "AI Chỉnh Sửa Hình Ảnh",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Chỉnh sửa ánh sáng, tông màu (Color Grading) và các yếu tố hình ảnh trực tiếp bằng câu lệnh ngôn ngữ tự nhiên.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "✨",
        "cover_gradient": "from-teal-950 to-emerald-900",
        "inputs": [
            {"name": "instruction", "label": "Câu lệnh chỉnh sửa", "type": "textarea", "placeholder": "Ví dụ: Biến khung cảnh ban ngày thành đêm mưa giông bão neon, thêm ánh sáng xanh cyan từ góc trái...", "required": True},
            {"name": "color_grading", "label": "Bộ màu LUTs", "type": "select", "options": ["Teal & Orange (Hollywood Action)", "Bleach Bypass (Chiến tranh / Giật gân)", "Matrix Green Tint (Sci-fi Hacker)", "Vintage Film Kodachrome", "Moody Monochrome (Đen trắng điện ảnh)"]}
        ]
    },
    {
        "id": "background-remover",
        "name": "AI Tách Nền",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Tách nền nhân vật, đạo cụ siêu chính xác từng sợi tóc, xuất file định dạng PNG trong suốt để ghép vào cảnh phim.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "✂️",
        "cover_gradient": "from-rose-950 to-pink-900",
        "inputs": [
            {"name": "image_input", "label": "Chọn hình ảnh cần tách nền", "type": "file", "accept": "image/*"},
            {"name": "edge_refinement", "label": "Xử lý viền tóc & chi tiết mịn", "type": "select", "options": ["Tối ưu viền mềm (Chân dung nhân vật)", "Viền sắc nét (Vật thể / Đạo cụ)", "Khử ám màu viền (Spill Suppression)"]}
        ]
    },
    {
        "id": "background-changer",
        "name": "AI Thay Đổi Bối Cảnh",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Thay thế nền hậu cảnh của diễn viên/nhân vật thành các bối cảnh viễn tưởng, phim trường ảo 3D chân thực.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🌆",
        "cover_gradient": "from-indigo-950 to-violet-900",
        "inputs": [
            {"name": "subject_image", "label": "Ảnh nhân vật", "type": "file", "accept": "image/*"},
            {"name": "new_environment", "label": "Mô tả bối cảnh mới", "type": "textarea", "placeholder": "Ví dụ: Phòng điều khiển phi thuyền không gian nhìn ra tinh vân màu tím rực rỡ...", "required": True},
            {"name": "lighting_match", "label": "Khớp ánh sáng chủ thể", "type": "select", "options": ["Tự động hòa trộn ánh sáng môi trường", "Ánh sáng tương phản cao (Rim light)", "Ánh sáng neon chiếu rọi"]}
        ]
    },
    {
        "id": "image-upscaler",
        "name": "AI Tăng Độ Phân Giải Ảnh",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Nâng cấp độ phân giải ảnh lên 2K, 4K siêu sắc nét, khử mờ nhòe và tái tạo chi tiết vi mô cho từng khung hình.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🔍",
        "cover_gradient": "from-cyan-950 to-teal-900",
        "inputs": [
            {"name": "scale_factor", "label": "Hệ số nâng cấp", "type": "select", "options": ["2x (Nâng lên 2K QHD)", "4x (Nâng lên 4K Ultra HD)", "Khử noise & tăng độ nét (Không tăng size)"]},
            {"name": "model_type", "label": "Thuật toán xử lý", "type": "select", "options": ["Real-ESRGAN Điện ảnh (Chi tiết da & vải chân thực)", "Anime / CG Sharpener", "Digital Art Enhancer"]}
        ]
    },
    {
        "id": "inpainting",
        "name": "AI Tô Lấp Hình Ảnh",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Xóa chi tiết thừa hoặc vẽ bổ sung đối tượng mới vào vùng chỉ định của khung hình kịch bản một cách liền mạch.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🖌️",
        "cover_gradient": "from-purple-950 to-blue-900",
        "inputs": [
            {"name": "target_area", "label": "Vùng cần xử lý", "type": "text", "placeholder": "Ví dụ: Góc phải màn hình, đối tượng đang cầm trên tay...", "required": True},
            {"name": "action_prompt", "label": "Nội dung cần lấp đầy hoặc xóa bỏ", "type": "textarea", "placeholder": "Xóa chiếc mic vô tình lọt vào khung hình / Thay thế bằng một thiết bị hologram phát sáng...", "required": True}
        ]
    },
    {
        "id": "logo-removal",
        "name": "AI Xóa Logo",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Xử lý xóa watermark, logo trên các tài nguyên ảnh được ủy quyền chỉnh sửa, khôi phục họa tiết nguyên bản.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🧼",
        "cover_gradient": "from-slate-900 to-indigo-950",
        "inputs": [
            {"name": "logo_position", "label": "Vị trí logo / watermark", "type": "select", "options": ["Góc dưới bên phải", "Góc dưới bên trái", "Góc trên bên phải", "Chính giữa mờ (Center watermark)", "Tự động nhận diện toàn ảnh"]},
            {"name": "permission_confirm", "label": "Xác nhận quyền sở hữu", "type": "select", "options": ["Tôi có toàn quyền chỉnh sửa tài nguyên này cho dự án"]}
        ]
    },
    {
        "id": "character-creator",
        "name": "AI Tạo Nhân Vật",
        "group": "image",
        "group_name": "AI Hình ảnh",
        "desc": "Thiết kế bộ hồ sơ nhân vật hình ảnh nhất quán (Model Sheet) từ nhiều góc: Chính diện, nghiêng 3/4, góc nghiêng 90 độ.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "👤",
        "cover_gradient": "from-violet-950 to-indigo-900",
        "inputs": [
            {"name": "char_name", "label": "Tên nhân vật", "type": "text", "placeholder": "Ví dụ: Maya Vũ", "required": True},
            {"name": "appearance", "label": "Đặc điểm nhận diện", "type": "textarea", "placeholder": "Tóc ngắn nhuộm tím ánh bạc, áo khoác trench coat đen chống nước, mắt kính AR công nghệ cao...", "required": True},
            {"name": "sheet_type", "label": "Dạng bảng mẫu nhân vật", "type": "select", "options": ["3 Góc chuẩn điện ảnh (Front, 3/4, Side view)", "Bộ biểu cảm 6 sắc thái (Vui, Giận, Lo âu, Kiên định, Bất ngờ, Trầm ngâm)", "Trang phục chiến đấu & Đạo cụ cá nhân"]}
        ]
    },

    # ==========================================
    # NHÓM 3: AI VIDEO (10 công cụ)
    # ==========================================
    {
        "id": "text-to-video",
        "name": "AI Chuyển Văn Bản Thành Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Tạo đoạn phim ngắn 4-10 giây từ kịch bản mô tả với chuyển động camera mượt mà chuẩn điện ảnh.",
        "badge": "FREE TIER",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "🎬",
        "cover_gradient": "from-fuchsia-950 to-pink-900",
        "inputs": [
            {"name": "prompt", "label": "Mô tả cảnh quay video", "type": "textarea", "placeholder": "Ví dụ: Drone bay lướt qua các tòa nhà chọc trời Sài Gòn 2088 trong mưa bão, ánh đèn neon phản chiếu trên các con sóng nước...", "required": True},
            {"name": "camera_motion", "label": "Chuyển động máy quay", "type": "select", "options": ["Drone Fly-through (Bay xuyên qua)", "Pan Left/Right (Lia ngang)", "Zoom In từ từ (Tiến gần)", "Orbit 360 độ (Xoay quanh nhân vật)", "Tilt Up / Down (Nâng/Hạ máy)"]},
            {"name": "duration", "label": "Thời lượng video", "type": "select", "options": ["5 giây (Chuẩn)", "10 giây (Mở rộng)"]},
            {"name": "fps_quality", "label": "Chất lượng khung hình", "type": "select", "options": ["1080p Full HD (24 fps)", "720p Fast Render (30 fps)"]}
        ]
    },
    {
        "id": "image-to-video",
        "name": "AI Chuyển Ảnh Thành Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Thổi hồn vào bức ảnh tĩnh concept art hoặc storyboard, tạo chuyển động tự nhiên cho nhân vật và môi trường.",
        "badge": "FREE TIER",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "🎞️",
        "cover_gradient": "from-purple-950 to-indigo-900",
        "inputs": [
            {"name": "source_image", "label": "Ảnh nguồn Storyboard", "type": "file", "accept": "image/*"},
            {"name": "motion_prompt", "label": "Mô tả chuyển động", "type": "textarea", "placeholder": "Mưa rơi liên tục, tà áo bay trong gió, mắt nhân vật chớp nhẹ và quay đầu sang phải...", "required": True},
            {"name": "motion_intensity", "label": "Cường độ chuyển động", "type": "select", "options": ["Nhẹ nhàng tinh tế (Subtle)", "Vừa phải (Moderate)", "Nhanh & kịch tính (Dynamic)"]}
        ]
    },
    {
        "id": "video-to-video",
        "name": "AI Chuyển Đổi Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Chuyển đổi phong cách video (Style Transfer): biến cảnh quay thực tế thành phim hoạt hình Anime, Cyberpunk hoặc 3D.",
        "badge": "FREE TIER",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "🌀",
        "cover_gradient": "from-blue-950 to-cyan-900",
        "inputs": [
            {"name": "target_style", "label": "Phong cách chuyển đổi", "type": "select", "options": ["Anime Nhật Bản (Ghibli / Makoto Shinkai)", "Cyberpunk Neon Glow", "Claymation (Đất nặn hoạt hình)", "Tranh sơn dầu chuyển động (Van Gogh Style)", "Retro 80s VHS Synthwave"]},
            {"name": "style_strength", "label": "Độ biến đổi phong cách", "type": "select", "options": ["70% (Giữ cấu trúc chuyển động gốc)", "90% (Biến đổi mạnh mẽ)", "50% (Phủ nhẹ hiệu ứng)"]}
        ]
    },
    {
        "id": "video-upscaler",
        "name": "AI Tăng Độ Phân Giải Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Nâng cấp chất lượng video lên 4K 60fps, bù khung hình nội suy (Frame Interpolation) mượt mà không bị giật lag.",
        "badge": "LOCAL",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "📺",
        "cover_gradient": "from-emerald-950 to-teal-900",
        "inputs": [
            {"name": "target_res", "label": "Độ phân giải mong muốn", "type": "select", "options": ["1080p Full HD -> 4K Ultra HD", "720p -> 1080p 60fps", "Khử hạt nhiễu (Denoise & Deblur)"]},
            {"name": "frame_rate", "label": "Tốc độ khung hình mượt mà", "type": "select", "options": ["Tăng gấp đôi khung hình (24fps -> 48fps Cinematic)", "60fps Siêu mượt (Ultra Smooth)"]}
        ]
    },
    {
        "id": "video-translator",
        "name": "AI Dịch Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Dịch toàn diện video: Nhận diện giọng nói -> Dịch nội dung -> Lồng tiếng song ngữ -> Đồng bộ khẩu hình miệng.",
        "badge": "FREE TIER",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "🌐",
        "cover_gradient": "from-amber-950 to-yellow-900",
        "inputs": [
            {"name": "source_lang", "label": "Ngôn ngữ gốc của video", "type": "select", "options": ["Tiếng Việt", "English", "日本語", "한국어", "中文"]},
            {"name": "target_lang", "label": "Ngôn ngữ dịch tới", "type": "select", "options": ["English (US)", "Tiếng Việt", "日本語", "한국어", "Français", "Deutsch"]},
            {"name": "voice_mode", "label": "Giọng đọc lồng tiếng", "type": "select", "options": ["Giữ nguyên chất giọng gốc (Voice Cloning)", "Giọng diễn viên điện ảnh chuyên nghiệp", "Chỉ xuất phụ đề song ngữ (Không lồng tiếng)"]},
            {"name": "export_format", "label": "Định dạng xuất", "type": "select", "options": ["Video MP4 hoàn chỉnh (Đã ghép tiếng + Sub)", "File âm thanh MP3 lồng tiếng riêng", "File phụ đề .SRT"]}
        ]
    },
    {
        "id": "video-editor",
        "name": "AI Chỉnh Sửa Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Tự động phân tích cảnh, cắt bỏ đoạn thừa, tạo chuyển cảnh điện ảnh (Cinematic Transitions) và thêm hiệu ứng âm thanh.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "✂️",
        "cover_gradient": "from-red-950 to-rose-900",
        "inputs": [
            {"name": "edit_goal", "label": "Mục tiêu biên tập", "type": "select", "options": ["Tạo trailer phim hấp dẫn (1-2 phút)", "Cắt đoạn highlight điểm nhấn", "Cắt gọt loại bỏ khoảng lặng (Silence removal)", "Biên tập định dạng dọc cho TikTok / Shorts"]},
            {"name": "transition_style", "label": "Kiểu chuyển cảnh", "type": "select", "options": ["Glitch & Fast Whip (Khoa học viễn tưởng)", "Film Burn & Light Leak (Điện ảnh cổ điển)", "Smooth Zoom & Slide (Hiện đại)", "Hard Cut theo nhịp Bass"]}
        ]
    },
    {
        "id": "video-scene-generator",
        "name": "AI Tạo Phân Cảnh Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Tạo tự động chuỗi video clip đại diện cho các phân cảnh trong kịch bản để phục vụ việc xem trước (Pre-visualization).",
        "badge": "FREE TIER",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "📽️",
        "cover_gradient": "from-violet-950 to-purple-900",
        "inputs": [
            {"name": "scene_prompt", "label": "Kịch bản phân cảnh", "type": "textarea", "placeholder": "Cảnh 1: Căn cứ bí mật dưới lòng đất ngập nước...", "required": True},
            {"name": "shot_types", "label": "Bộ góc máy mong muốn", "type": "select", "options": ["Toàn cảnh mở đầu (Establishing Shot)", "Trung cảnh hành động (Medium Action)", "Cận cảnh cảm xúc (Emotional Close-up)"]}
        ]
    },
    {
        "id": "video-summarizer",
        "name": "AI Tóm Tắt Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Quét video, trích xuất các khoảnh khắc quan trọng nhất và xuất video tóm tắt ngắn (Recap highlight) trong 60 giây.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "⚡",
        "cover_gradient": "from-indigo-950 to-blue-900",
        "inputs": [
            {"name": "target_duration", "label": "Thời lượng video tóm tắt", "type": "select", "options": ["30 giây (TikTok Teaser)", "60 giây (Shorts / Reels)", "3 phút (Bản tóm tắt chi tiết)"]},
            {"name": "focus_metric", "label": "Tiêu chí trích xuất điểm nhấn", "type": "select", "options": ["Khoảnh khắc hành động kịch tính nhất", "Các câu thoại đắt giá nhất", "Sự thay đổi cảm xúc nhân vật"]}
        ]
    },
    {
        "id": "subtitle-remover",
        "name": "AI Xóa Phụ Đề",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Xóa phụ đề cứng (Hardcoded subtitles) in đè trên video dự án có bản quyền, tái tạo vùng hình ảnh bị che mượt mà.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🧹",
        "cover_gradient": "from-slate-900 to-zinc-900",
        "inputs": [
            {"name": "subtitle_position", "label": "Vị trí phụ đề cần xóa", "type": "select", "options": ["1/4 đáy màn hình (Vị trí phụ đề tiêu chuẩn)", "Góc trên màn hình", "Toàn màn hình"]},
            {"name": "inpainting_fill", "label": "Thuật toán lấp đầy", "type": "select", "options": ["AI Video Inpainting (Khôi phục chi tiết môi trường)", "Làm mờ chuyển động nhẹ (Fast Blur)"]}
        ]
    },
    {
        "id": "video-logo-removal",
        "name": "AI Xóa Logo Trong Video",
        "group": "video",
        "group_name": "AI Video",
        "desc": "Tẩy xóa logo tĩnh hoặc động trên video thuộc quyền sở hữu của bạn, giữ nguyên chất lượng khung hình nền.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🧼",
        "cover_gradient": "from-stone-900 to-neutral-900",
        "inputs": [
            {"name": "corner_area", "label": "Khu vực logo", "type": "select", "options": ["Góc trên bên phải", "Góc dưới bên phải", "Góc trên bên trái", "Góc dưới bên trái"]},
            {"name": "tracking_mode", "label": "Chế độ theo dõi", "type": "select", "options": ["Logo tĩnh cố định vị trí", "Logo động chuyển dịch theo khung hình"]}
        ]
    },

    # ==========================================
    # NHÓM 4: AI ÂM THANH (8 công cụ)
    # ==========================================
    {
        "id": "text-to-speech",
        "name": "AI Chuyển Văn Bản Thành Giọng",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Chuyển văn bản thành giọng đọc người thật truyền cảm, đầy đủ ngữ điệu tự nhiên tiếng Việt Bắc/Nam và tiếng Anh.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🗣️",
        "cover_gradient": "from-teal-950 to-green-900",
        "inputs": [
            {"name": "text", "label": "Nội dung cần chuyển thành giọng nói", "type": "textarea", "placeholder": "Ví dụ: Năm 2088, thành phố không bao giờ ngủ, những cơn mưa axit nhuộm tím bầu trời...", "required": True},
            {"name": "voice", "label": "Giọng đọc AI", "type": "select", "options": ["Minh Anh (Nữ miền Bắc - Dịu dàng, truyền cảm)", "Tuấn Nam (Nam miền Bắc - Trầm ấm, điện ảnh)", "Hoài Bảo (Nam miền Nam - Tự nhiên, đời thường)", "Như Quỳnh (Nữ miền Nam - Trong trẻo, thanh lịch)", "David (Nam chuẩn Mỹ - Điện ảnh Hollywood)", "Emily (Nữ chuẩn Anh - Sang trọng)"]},
            {"name": "speed", "label": "Tốc độ đọc", "type": "select", "options": ["1.0x (Chuẩn)", "0.9x (Chậm truyền cảm)", "1.15x (Nhanh vừa)", "1.25x (Thuyết minh tin tức)"]}
        ]
    },
    {
        "id": "speech-to-text",
        "name": "AI Chuyển Giọng Thành Văn Bản",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Chuyển file ghi âm, lời thoại hoặc video thành văn bản chính xác với độ trễ thấp, tự động ngắt câu và viết hoa.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🎧",
        "cover_gradient": "from-sky-950 to-blue-900",
        "inputs": [
            {"name": "audio_file", "label": "File âm thanh / ghi âm", "type": "file", "accept": "audio/*,video/*"},
            {"name": "language_hint", "label": "Ngôn ngữ chính", "type": "select", "options": ["Tiếng Việt", "English", "Đa ngôn ngữ kết hợp (Chèn từ mượn tiếng Anh)"]},
            {"name": "timestamp_mode", "label": "Đánh dấu mốc thời gian", "type": "select", "options": ["Đánh dấu từng câu kèm Timecode", "Chỉ xuất văn bản thuần (Plain text)"]}
        ]
    },
    {
        "id": "voice-cloning",
        "name": "AI Nhân Bản Giọng",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Nhân bản mẫu giọng nói đặc trưng của diễn viên (chỉ áp dụng khi có sự đồng ý) để thu âm lại thoại bị lỗi mà không cần vào phòng thu.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🧬",
        "cover_gradient": "from-indigo-950 to-purple-900",
        "inputs": [
            {"name": "sample_name", "label": "Tên mẫu giọng", "type": "text", "placeholder": "Ví dụ: Giọng Diễn viên Nam Chính", "required": True},
            {"name": "consent_agreement", "label": "Cam kết bản quyền", "type": "select", "options": ["Tôi đã có văn bản thỏa thuận sử dụng mẫu giọng này cho dự án"]},
            {"name": "sample_audio", "label": "File mẫu giọng (10 - 30 giây)", "type": "file", "accept": "audio/*"},
            {"name": "test_script", "label": "Câu thoại muốn thử nghiệm", "type": "textarea", "placeholder": "Nhập câu thoại để nhân bản giọng đọc..."}
        ]
    },
    {
        "id": "voice-changer",
        "name": "AI Thay Đổi Giọng",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Biến đổi giọng nói của bạn thành giọng người ngoài hành tinh, robot, nhân vật phản diện hoặc trẻ em.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🎭",
        "cover_gradient": "from-violet-950 to-fuchsia-900",
        "inputs": [
            {"name": "voice_filter", "label": "Bộ lọc giọng biến đổi", "type": "select", "options": ["Trí tuệ nhân tạo Robot (Cyber AI)", "Nhân vật phản diện trầm đục (Deep Villain)", "Giọng phát thanh qua bộ đàm (Walkie-Talkie Radio)", "Giọng qua điện thoại cổ (Vintage Phone)", "Thiên thần vang vọng (Reverb Ethereal)"]},
            {"name": "pitch_shift", "label": "Điều chỉnh cao độ", "type": "select", "options": ["Giữ nguyên cao độ", "Hạ trầm 3 tông (Deep tone)", "Tăng cao 3 tông (High pitch)"]}
        ]
    },
    {
        "id": "podcast-generator",
        "name": "AI Tạo Podcast",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Tạo kịch bản và xuất file âm thanh cuộc trò chuyện podcast 2 người dẫn (Host & Guest) bàn luận sâu sắc về bộ phim.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "🎙️",
        "cover_gradient": "from-amber-950 to-orange-900",
        "inputs": [
            {"name": "podcast_topic", "label": "Chủ đề thảo luận Podcast", "type": "text", "placeholder": "Ví dụ: Giải mã cái kết và ý nghĩa triết học trong Mắt Bão 2088", "required": True},
            {"name": "dialogue_vibe", "label": "Không khí trò chuyện", "type": "select", "options": ["Hài hước thân mật như bạn bè", "Chuyên sâu học thuật & phân tích góc quay", "Tranh luận đối lập 2 luồng quan điểm (Khen vs Chê)"]},
            {"name": "length", "label": "Thời lượng dự kiến", "type": "select", "options": ["Ngắn 3 phút (Podcast Highlight)", "Trung bình 5-7 phút", "Dài 10 phút"]}
        ]
    },
    {
        "id": "audio-translator",
        "name": "AI Dịch Âm Thanh",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Dịch trực tiếp âm thanh từ tiếng nước ngoài sang tiếng Việt hoặc ngược lại, xuất file âm thanh lời đọc chuẩn ngữ điệu.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🔊",
        "cover_gradient": "from-emerald-950 to-teal-900",
        "inputs": [
            {"name": "source_lang", "label": "Ngôn ngữ nguồn", "type": "select", "options": ["English", "Tiếng Việt", "日本語", "한국어", "Español"]},
            {"name": "target_lang", "label": "Ngôn ngữ đầu ra", "type": "select", "options": ["Tiếng Việt", "English (Mỹ)", "日本語"]},
            {"name": "accent", "label": "Phong cách truyền cảm", "type": "select", "options": ["Tự nhiên chuẩn đài truyền hình", "Thân mật gần gũi", "Chuyên nghiệp hội nghị"]}
        ]
    },
    {
        "id": "background-music",
        "name": "AI Tạo Nhạc Nền",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Sinh giai điệu nhạc nền (OST, BGM) điện ảnh không dính bản quyền theo cảm xúc: hồi hộp, hùng tráng, lãng mạn.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🎵",
        "cover_gradient": "from-pink-950 to-purple-900",
        "inputs": [
            {"name": "mood", "label": "Cảm xúc âm nhạc (Mood)", "type": "select", "options": ["Hồi hộp dồn dập (Suspense / Thriller)", "Hùng tráng viễn chinh (Epic Orchestral)", "Cyberpunk Synthwave 80s (Điện tử hoài niệm)", "Trầm buồn lắng đọng (Melancholic Piano)", "Bình yên thư giãn (Ambient Chill)"]},
            {"name": "instrumentation", "label": "Nhạc cụ chủ đạo", "type": "select", "options": ["Dàn nhạc giao hưởng (Strings & Brass)", "Nhạc cụ tổng hợp (Synthesizer & 808 Bass)", "Đàn Piano độc tấu & Cello", "Nhạc cụ dân tộc kết hợp hiện đại (Cổ phong Hybrid)"]},
            {"name": "tempo", "label": "Nhịp độ (BPM)", "type": "select", "options": ["Chậm rãi (65 - 80 BPM)", "Vừa phải (90 - 110 BPM)", "Nhanh sôi động (125 - 140 BPM)"]}
        ]
    },
    {
        "id": "noise-reduction",
        "name": "AI Khử Nhiễu",
        "group": "audio",
        "group_name": "AI Âm thanh",
        "desc": "Khử triệt để tiếng ồn gió, tiếng quạt máy, tiếng vọng phòng (reverb) và tạp âm môi trường, mang lại giọng thu chuẩn phòng thu.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🛡️",
        "cover_gradient": "from-blue-950 to-cyan-900",
        "inputs": [
            {"name": "noise_type", "label": "Loại tạp âm cần khử", "type": "select", "options": ["Tiếng gió & tiếng thở mạnh", "Tiếng quạt / điều hòa / hum rù rù", "Tiếng vang phòng lớn (De-reverb)", "Tiếng còi xe & môi trường đường phố"]},
            {"name": "clarity_boost", "label": "Tăng cường độ trong trẻo của giọng", "type": "select", "options": ["Cân bằng tự nhiên (Giữ trọn chất giọng)", "Tăng tối đa độ rõ (Speech clarity boost)", "Chuẩn phát thanh podcast"]}
        ]
    },

    # ==========================================
    # NHÓM 5: AI MARKETING (7 công cụ)
    # ==========================================
    {
        "id": "product-review",
        "name": "AI Đánh Giá Sản Phẩm",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Tạo bài viết đánh giá sản phẩm điện ảnh, máy quay, lens, phần mềm hoặc phụ kiện công nghệ chân thực, thuyết phục.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "⭐",
        "cover_gradient": "from-yellow-950 to-amber-900",
        "inputs": [
            {"name": "product_name", "label": "Tên sản phẩm / Thiết bị", "type": "text", "placeholder": "Ví dụ: Máy quay Sony FX3 / Vé xem phim Mắt Bão", "required": True},
            {"name": "pros_cons", "label": "Ưu điểm & Nhược điểm chính", "type": "textarea", "placeholder": "Nhập các điểm mạnh, điểm yếu nổi bật...", "required": True},
            {"name": "target_user", "label": "Đối tượng khách hàng khuyên dùng", "type": "text", "placeholder": "Ví dụ: Nhà làm phim độc lập, Content Creator..."}
        ]
    },
    {
        "id": "product-video",
        "name": "AI Tạo Video Sản Phẩm",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Lên kịch bản video giới thiệu sản phẩm viral, từng giây từng khung hình (Storyboard script) tối ưu tỷ lệ chuyển đổi.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "📦",
        "cover_gradient": "from-orange-950 to-red-900",
        "inputs": [
            {"name": "product_desc", "label": "Mô tả sản phẩm & Tính năng độc đáo (USP)", "type": "textarea", "placeholder": "Nhập công dụng độc quyền của sản phẩm...", "required": True},
            {"name": "video_length", "label": "Thời lượng video", "type": "select", "options": ["15 giây (Story / Bumper Ads)", "30 giây (TikTok viral)", "60 giây (Review chi tiết chuyển đổi cao)"]},
            {"name": "selling_hook", "label": "Góc tiếp cận Hook", "type": "select", "options": ["Nêu vấn đề nhức nhối & đưa ra giải pháp", "So sánh trước và sau (Before & After)", "Bí mật chuyên gia ít người biết"]}
        ]
    },
    {
        "id": "ad-script",
        "name": "AI Viết Kịch Bản Quảng Cáo",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Viết kịch bản quảng cáo TVC chuẩn truyền hình 15s/30s/60s với thông điệp sắc bén, hình ảnh ẩn dụ cuốn hút.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "📣",
        "cover_gradient": "from-red-950 to-pink-900",
        "inputs": [
            {"name": "brand_name", "label": "Thương hiệu & Tên chiến dịch", "type": "text", "placeholder": "Ví dụ: CINAI Studio - Đột phá sáng tạo 2026", "required": True},
            {"name": "core_message", "label": "Thông điệp cốt lõi (Key Message)", "type": "textarea", "placeholder": "Thông điệp duy nhất bạn muốn đọng lại trong tâm trí người xem...", "required": True},
            {"name": "format", "label": "Thời lượng TVC", "type": "select", "options": ["TVC 15 giây (Nhắc nhớ thương hiệu)", "TVC 30 giây (Chuẩn truyền hình)", "Brand Film 60 giây (Chạm cảm xúc)"]}
        ]
    },
    {
        "id": "tiktok-content",
        "name": "AI Tạo Nội Dung TikTok",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Tạo kịch bản TikTok giữ chân người xem 3 giây đầu tiên (Hook), nội dung kịch tính và lời kêu gọi hành động (CTA) bùng nổ.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "📱",
        "cover_gradient": "from-fuchsia-950 to-indigo-900",
        "inputs": [
            {"name": "topic", "label": "Chủ đề video TikTok", "type": "text", "placeholder": "Ví dụ: 3 sự thật giật mình về hậu trường kỹ xảo AI trong phim điện ảnh", "required": True},
            {"name": "hook_style", "label": "Phong cách câu Hook mở đầu", "type": "select", "options": ["Cảnh báo / Bí mật ('Đừng lướt qua nếu bạn...')", "Câu hỏi gây sốc ('Bạn có biết tại sao...')", "Thách thức dư luận ('Mọi người đều nghĩ sai về...')", "Kể chuyện ly kỳ ('Chuyện xảy ra lúc 2h sáng...')"]},
            {"name": "target_views", "label": "Mục tiêu bài viết", "type": "select", "options": ["Kéo Follow & Tương tác thảo luận", "Điều hướng xem trailer phim đầy đủ", "Bán vé / Quảng bá khóa học"]}
        ]
    },
    {
        "id": "youtube-script",
        "name": "AI Viết Kịch Bản YouTube",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Viết kịch bản video dài YouTube (8 - 15 phút) cấu trúc giữ chân tỷ lệ xem cao: Teaser -> Intro -> Thân bài -> Giữ nhịp -> Outro.",
        "badge": "FREE TIER",
        "cost": 1,
        "status": "Hoạt động",
        "icon": "▶️",
        "cover_gradient": "from-red-950 to-rose-950",
        "inputs": [
            {"name": "video_title", "label": "Tiêu đề video YouTube (Đã tối ưu Click)", "type": "text", "placeholder": "Ví dụ: Tôi đã làm một bộ phim điện ảnh 4K hoàn toàn bằng AI như thế nào?", "required": True},
            {"name": "key_points", "label": "Các ý chính cần trình bày", "type": "textarea", "placeholder": "Liệt kê các bước thực hiện, thử thách gặp phải và kết quả đạt được...", "required": True},
            {"name": "host_persona", "label": "Phong cách người dẫn kênh", "type": "select", "options": ["Năng lượng, hào hứng như MrBeast", "Điềm đạm, sâu sắc như Vox / Johnny Harris", "Hài hước, gần gũi công nghệ", "Thầy giáo chia sẻ kiến thức tận tình"]}
        ]
    },
    {
        "id": "social-caption",
        "name": "AI Viết Mô Tả Mạng Xã Hội",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Soạn thảo bài viết đăng mạng xã hội (Facebook, Instagram, Threads, LinkedIn) với định dạng bắt mắt, emoji chọn lọc và dòng ngắt nhịp.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "💬",
        "cover_gradient": "from-blue-950 to-indigo-900",
        "inputs": [
            {"name": "platform", "label": "Nền tảng đăng bài", "type": "select", "options": ["Facebook (Bài viết tương tác cộng đồng)", "Instagram (Ngắn gọn, hình ảnh kèm thẩm mỹ)", "Threads (Trò chuyện chân thành ngắn)", "LinkedIn (Chuyên nghiệp, câu chuyện bài học sự nghiệp)"]},
            {"name": "post_content", "label": "Nội dung / Tin tức cần chia sẻ", "type": "textarea", "placeholder": "Thông báo ra mắt dự án phim mới, tuyển diễn viên hoặc hậu trường...", "required": True},
            {"name": "cta_goal", "label": "Lời kêu gọi hành động (Call To Action)", "type": "select", "options": ["Thảo luận bình luận bên dưới", "Bấm link xem trailer / bio", "Chia sẻ bài viết để nhận quà", "Đăng ký tham gia sự kiện"]}
        ]
    },
    {
        "id": "hashtag-generator",
        "name": "AI Tạo Hashtag",
        "group": "marketing",
        "group_name": "AI Marketing",
        "desc": "Tạo bộ thẻ bắt xu hướng (Hashtags) phân loại theo quy mô: Thẻ quy mô lớn (>1M), Thẻ ngách (100K-500K) và Thẻ thương hiệu riêng.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "#️⃣",
        "cover_gradient": "from-teal-950 to-cyan-900",
        "inputs": [
            {"name": "keywords", "label": "Từ khóa chính của dự án", "type": "text", "placeholder": "Ví dụ: làm phim AI, điện ảnh viễn tưởng, sci-fi saigon, cinema 2088", "required": True},
            {"name": "platform_target", "label": "Mục tiêu nền tảng", "type": "select", "options": ["TikTok (3-5 hashtag cô đọng)", "Instagram (15-20 hashtag phân tầng)", "YouTube (Hashtag đề xuất tìm kiếm)"]}
        ]
    },

    # ==========================================
    # NHÓM 6: AI DEVELOPER TOOLS & AGENT (8 công cụ)
    # ==========================================
    {
        "id": "ai-chatbot",
        "name": "AI Trò Chuyện",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Trợ lý đối thoại thông minh 24/7, am hiểu toàn bộ dự án phim, hỗ trợ biên kịch, đạo diễn và phân tích kịch bản tức thì.",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🤖",
        "cover_gradient": "from-indigo-950 to-violet-900",
        "inputs": [
            {"name": "system_prompt", "label": "Vai trò của Trợ lý", "type": "select", "options": ["Cố vấn Kịch bản kỳ cựu Hollywood", "Đạo diễn hình ảnh (DoP) tư vấn góc máy", "Chuyên gia kỹ xảo VFX & CGI", "Nhà sản xuất kiểm soát chi phí & ngân sách"]},
            {"name": "user_query", "label": "Câu hỏi / Yêu cầu của bạn", "type": "textarea", "placeholder": "Hỏi bất kỳ điều gì về dự án, nhân vật, kỹ thuật làm phim...", "required": True}
        ]
    },
    {
        "id": "code-assistant",
        "name": "AI Trợ Lý Lập Trình",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Hỗ trợ viết mã nguồn tự động hóa pipeline dựng phim (Python FFmpeg script, Blender Python API, Webhook tích hợp).",
        "badge": "FREE",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "💻",
        "cover_gradient": "from-slate-900 to-cyan-950",
        "inputs": [
            {"name": "task_desc", "label": "Mô tả bài toán cần viết code", "type": "textarea", "placeholder": "Ví dụ: Viết script Python dùng FFmpeg để cắt ghép hàng loạt video, chèn watermark góc phải và xuất định dạng H.264...", "required": True},
            {"name": "language", "label": "Ngôn ngữ lập trình", "type": "select", "options": ["Python (FFmpeg, OpenCV, AI Scripts)", "JavaScript / Node.js (Web & API)", "Bash / PowerShell Script", "Blender Python API", "HTML / CSS Canvas Animation"]}
        ]
    },
    {
        "id": "document-analyzer",
        "name": "AI Phân Tích Tài Liệu",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Phân tích tài liệu PDF, DOCX, hợp đồng sản xuất phim, tiểu thuyết nguyên tác để trích xuất nhân vật, bối cảnh và pháp lý.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "📑",
        "cover_gradient": "from-blue-950 to-indigo-900",
        "inputs": [
            {"name": "document_text", "label": "Nội dung văn bản tài liệu", "type": "textarea", "placeholder": "Dán nội dung hợp đồng hoặc văn bản kịch bản cần phân tích...", "required": True},
            {"name": "extract_mode", "label": "Mục tiêu phân tích", "type": "select", "options": ["Trích xuất danh sách nhân vật & bối cảnh", "Rà soát điều khoản pháp lý & bản quyền", "Tóm tắt các mốc thời gian sự kiện", "Kiểm tra tính logic và mâu thuẫn cốt truyện"]}
        ]
    },
    {
        "id": "image-analyzer",
        "name": "AI Phân Tích Hình Ảnh",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Phân tích bố cục thị giác, bảng phối màu (Color Palette), góc chiếu sáng và tỷ lệ vàng của khung hình điện ảnh.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "👁️",
        "cover_gradient": "from-teal-950 to-slate-900",
        "inputs": [
            {"name": "image_input", "label": "Upload ảnh khung hình", "type": "file", "accept": "image/*"},
            {"name": "analysis_depth", "label": "Độ sâu phân tích", "type": "select", "options": ["Bố cục (Quy tắc 1/3, đường dẫn, tỷ lệ vàng)", "Ánh sáng (Key light, Fill light, Rim light)", "Bảng mã màu HEX (Color Harmony)", "Gợi ý thông số máy ảnh (Tiêu cự, khẩu độ phù hợp)"]}
        ]
    },
    {
        "id": "ai-agent",
        "name": "AI Tác Tử Tự Hành",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Tác tử AI tự hành: Giao một mục tiêu tổng thể, Agent sẽ tự động lập kế hoạch nhiều bước và thực thi tuần tự từ kịch bản đến video.",
        "badge": "PRO",
        "cost": 2,
        "status": "Hoạt động",
        "icon": "⚡",
        "cover_gradient": "from-purple-950 to-red-950",
        "inputs": [
            {"name": "agent_goal", "label": "Mục tiêu tổng thể (Goal)", "type": "textarea", "placeholder": "Ví dụ: Tự động lên ý tưởng phim ngắn 1 phút về đề tài bảo vệ môi trường biển miền Trung, viết kịch bản 3 cảnh, tạo lời thoại và gợi ý prompt hình ảnh cho từng cảnh.", "required": True},
            {"name": "autonomy_level", "label": "Mức độ tự hành", "type": "select", "options": ["Tự động hoàn toàn (Full Auto - 5 Bước)", "Hỏi xác nhận trước mỗi bước (Human in the loop)", "Chỉ lập bản kế hoạch thực thi (Planning Only)"]}
        ]
    },
    {
        "id": "ai-embedding",
        "name": "AI Nhúng Vector",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Tính toán vector nhúng ngữ nghĩa (Text Embeddings) cho kịch bản, lời thoại để phân nhóm hoặc xây dựng hệ thống gợi ý phim.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "📐",
        "cover_gradient": "from-emerald-950 to-cyan-950",
        "inputs": [
            {"name": "text_input", "label": "Đoạn văn bản cần nhúng vector", "type": "textarea", "placeholder": "Nhập văn bản cần tính vector ngữ nghĩa...", "required": True},
            {"name": "dimensions", "label": "Số chiều không gian Vector", "type": "select", "options": ["768 chiều (Chuẩn BERT / Nomic)", "1536 chiều (High-Precision)", "256 chiều (Fast Cosine Clustering)"]}
        ]
    },
    {
        "id": "semantic-search",
        "name": "AI Tìm Kiếm Ngữ Nghĩa",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Tìm kiếm kịch bản, cảnh quay và tài nguyên theo ý niệm ngữ nghĩa (Semantic) thay vì chỉ so khớp từ khóa chính xác.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "🔎",
        "cover_gradient": "from-blue-950 to-purple-950",
        "inputs": [
            {"name": "search_query", "label": "Tìm kiếm theo ý niệm", "type": "text", "placeholder": "Ví dụ: Cảnh nhân vật cảm thấy cô đơn giữa thành phố đông đúc...", "required": True},
            {"name": "search_scope", "label": "Phạm vi tìm kiếm", "type": "select", "options": ["Tất cả phân cảnh trong dự án hiện tại", "Toàn bộ thư viện nhân vật & bối cảnh", "Kho tài nguyên âm thanh & hình ảnh"]}
        ]
    },
    {
        "id": "api-manager",
        "name": "AI Quản Lý API",
        "group": "dev",
        "group_name": "AI Nhà phát triển & Tác tử",
        "desc": "Quản lý kết nối nhà cung cấp AI nội bộ, kiểm tra trạng thái hoạt động (Healthcheck), số dư Credits và cấu hình Free Mode.",
        "badge": "LOCAL",
        "cost": 0,
        "status": "Hoạt động",
        "icon": "⚙️",
        "cover_gradient": "from-zinc-900 to-slate-900",
        "inputs": [
            {"name": "check_service", "label": "Kiểm tra dịch vụ", "type": "select", "options": ["Kiểm tra toàn bộ hệ thống API nội bộ (Local NLP, Speech, Canvas)", "Xem thông tin số dư và hạn mức Credits", "Reset số dư về mặc định 100 Credits (Thử nghiệm)"]}
        ]
    }
]

CATEGORIES = [
    {"id": "all", "name": "Tất cả công cụ", "count": len(TOOLS_CATALOG)},
    {"id": "movie", "name": "AI Phim", "count": 10},
    {"id": "image", "name": "AI Hình ảnh", "count": 8},
    {"id": "video", "name": "Video AI", "count": 10},
    {"id": "audio", "name": "AI Âm thanh", "count": 8},
    {"id": "marketing", "name": "AI Marketing", "count": 7},
    {"id": "dev", "name": "AI Nhà phát triển & Tác tử", "count": 8},
]
