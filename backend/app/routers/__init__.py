"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。

注册顺序很重要：整改申请、施工进度这类固定多段路径必须先于资源通用动态路由
注册；资源路由的 entry_id 同时使用 :int 转换器，使非数字第二段自然落到专用路由，
而不是被 /api/{module}/{entry_id} 吞掉后返回 422。
"""
from app.routers import resource, progress_router, rectify_router

ROUTERS = [rectify_router, progress_router, resource]
