# W3合成像素实验

{
  "status": "complete",
  "planned": 300,
  "completed": 300,
  "success": 258,
  "failed": 42,
  "pnp_frames": 3000,
  "pnp_failed": 27,
  "baseline_passed": true
}

固定20帧；任一PnP失败则该次手眼试次拒收，失败帧与原因保留。图为成功条件下均值±样本SD。
当前为已知内参、零畸变、理想角点+高斯像素扰动，不是实际图像检测。留出为独立理想观测；可见候选筛选是仿真采集协议，不是主动规划收益。
