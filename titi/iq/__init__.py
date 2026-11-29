"""`titi iq` — nghiên cứu từ khóa, theo dõi đối thủ, chấm tiêu đề, giờ đăng, theo dõi sau khi đăng, audit kênh.

    titi iq keywords "truyện mẹ chồng" [...]   gợi ý tìm kiếm YouTube (miễn phí) + Trends (tùy chọn) + cạnh tranh (API key)
    titi iq rivals [list]                      đối thủ = channelId trong video top của từ khóa theo dõi (chỉ để báo cáo)
    titi iq track <video_id|truyện>            48 giờ đầu: view/giờ so với kênh mình, CTR, giữ chân → gợi ý
    titi iq audit                              kiểm nhãn, chương, hashtag, tag, mô tả, danh sách phát từng video đã đăng
    titi iq daily                              rivals + keywords theo data/iq/watch.json

Mọi số "nhu cầu" là ƯỚC LƯỢNG từ thứ hạng/độ phủ gợi ý tìm kiếm (và Google Trends nếu có), không phải lượng tìm kiếm thật.
Tài liệu: docs/IQ.md. Ngưỡng: config/pipeline.yaml → iq.
"""
